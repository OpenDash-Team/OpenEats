from ..repositories.restaurant_repository import RestaurantRepository
from ..schemas.restaurant import Restaurant
from ..schemas.customer import Customer, CustomerRole
from ..schemas.menu_section import MenuSection
from ..schemas.menu_item import MenuItem
from ..schemas.menu_item_request import MenuItemCreate, MenuItemUpdate
from ..schemas.menu import Menu
from ..schemas.restaurant_request import RestaurantCreate, RestaurantUpdate
from ..core.exceptions import DuplicateRestaurantError, RestaurantNotFoundError

UNCATEGORIZED_MENU_SECTION_ID = "uncategorized"
UNCATEGORIZED_MENU_SECTION_NAME = "Uncategorized"

class RestaurantService:
    def __init__(self, repository: RestaurantRepository):
        self.repository: RestaurantRepository = repository
    
    def list_restaurants(self, name=None, has_menu=None, sort_by=None, sort_desc=False):
        restaurantsList = [restaurant for restaurant in self.repository.get_all_restaurants() if restaurant.isActive]

        if name:
            restaurantsList = [r for r in restaurantsList if name.lower() in r.name.lower()]
        if has_menu is not None:
            restaurantsList = [r for r in restaurantsList if (r.hasMenu is not None) == has_menu]

        if sort_by:
            if sort_by not in Restaurant.model_fields:
                allowed_fields = ", ".join(Restaurant.model_fields.keys())
                raise ValueError(f"Invalid sort_by field: '{sort_by}'. Allowed fields: {allowed_fields}")

            def get_sort_value(r):
                val = getattr(r, sort_by)
                
                if sort_by == "hasMenu":
                    return val is None
                    
                return val if val is not None else ""

            restaurantsList.sort(key=get_sort_value, reverse=sort_desc)
            
        return restaurantsList

    def get_restaurant_by_id(self, restaurant_id: str):
        return self.repository.get_restaurant_by_id(restaurant_id)

    def get_restaurants_by_owner(self, owner_id: str) -> list[Restaurant]:
        return [
            restaurant
            for restaurant in self.repository.get_all_restaurants()
            if restaurant.ownerId == owner_id
        ]

    def get_managed_restaurants(self, user: Customer) -> list[Restaurant]:
        if user.role == CustomerRole.ADMIN:
            return self.repository.get_all_restaurants()
        return self.get_restaurants_by_owner(user.id)

    def create_restaurant(self, request: RestaurantCreate, owner_id: str) -> Restaurant:
        with self.repository.lock():
            restaurants = self.repository.get_all_restaurants()
            self._check_not_duplicate(restaurants, request.name, request.address)

            # id, type and hasMenu are filled in by the Restaurant model (new restaurants start with no menu)
            new_restaurant = Restaurant(**request.model_dump(), ownerId=owner_id)

            restaurants.append(new_restaurant)
            self.repository.save_restaurants(restaurants)

        return new_restaurant

    def deactivate_owned_restaurants(self, owner_id: str) -> None:
        with self.repository.lock():
            restaurants = self.repository.get_all_restaurants()
            owned_restaurants = [
                restaurant
                for restaurant in restaurants
                if restaurant.ownerId == owner_id and restaurant.isActive
            ]

            if not owned_restaurants:
                return

            for restaurant in owned_restaurants:
                restaurant.isActive = False

            self.repository.save_restaurants(restaurants)

    def update_restaurant(self, restaurant_id: str, request: RestaurantUpdate) -> Restaurant:
        with self.repository.lock():
            restaurants = self.repository.get_all_restaurants()
            restaurant = next((r for r in restaurants if r.id == restaurant_id), None)

            if restaurant is None:
                raise RestaurantNotFoundError(f"Restaurant with id '{restaurant_id}' is not found")

            # Fields that were not sent (or sent as null) keep their current value
            changes = request.model_dump(exclude_none=True)

            other_restaurants = [r for r in restaurants if r.id != restaurant_id]
            self._check_not_duplicate(other_restaurants, changes.get("name", restaurant.name), changes.get("address", restaurant.address))

            for field, value in changes.items():
                setattr(restaurant, field, value)

            self.repository.save_restaurants(restaurants)

        return restaurant

    def set_restaurant_active(self, restaurant_id: str, is_active: bool) -> Restaurant:
        with self.repository.lock():
            restaurants = self.repository.get_all_restaurants()
            restaurant = next((r for r in restaurants if r.id == restaurant_id), None)

            if restaurant is None:
                raise RestaurantNotFoundError(f"Restaurant with id '{restaurant_id}' is not found")

            restaurant.isActive = is_active
            self.repository.save_restaurants(restaurants)

        return restaurant

    def menu_items_by_id(self) -> dict[str, tuple[str, MenuItem]]:
        """Maps each menu item id to (restaurant id, menu item), across all restaurants."""
        menu_items = {}

        for restaurant in self.repository.get_all_restaurants():
            if restaurant.isActive and restaurant.hasMenu is not None:
                for menu_item in self._all_menu_items(restaurant.hasMenu.hasMenuSection):
                    menu_items[menu_item.id] = (restaurant.id, menu_item)

        return menu_items

    def _all_menu_items(self, menu_sections: MenuSection | list[MenuSection]) -> list[MenuItem]:
        section_list = (menu_sections if isinstance(menu_sections, list) else [menu_sections])
        menu_items = []

        for section in section_list:
            if section.hasMenuItem is not None:
                menu_items += (section.hasMenuItem if isinstance(section.hasMenuItem, list) else [section.hasMenuItem])

            if section.hasMenuSection is not None:
                menu_items += self._all_menu_items(section.hasMenuSection)

        return menu_items

    def _check_not_duplicate(self, restaurants: list[Restaurant], name: str, address: str) -> None:
        # Chains share names, so a restaurant only counts as a duplicate if the address matches too
        for restaurant in restaurants:
            if restaurant.name.lower() == name.lower() and restaurant.address.lower() == address.lower():
                raise DuplicateRestaurantError(f"A restaurant named '{name}' already exists at '{address}'")

    def _find_restaurant(self, restaurants: list[Restaurant], restaurant_id: str) -> Restaurant:
        for restaurant in restaurants:
            if restaurant.id == restaurant_id:
                return restaurant
        raise ValueError(f"Restaurant with id '{restaurant_id}' is not found")

    def _find_menu_section(self, menu_sections: MenuSection | list[MenuSection], menu_section_id: str) -> MenuSection:
        section_list = (menu_sections if isinstance(menu_sections, list) else [menu_sections])

        for menu_section in section_list:
            if menu_section.id == menu_section_id:
                return menu_section

            if menu_section.hasMenuSection is not None:
                try:
                    return self._find_menu_section(menu_section.hasMenuSection, menu_section_id)

                except ValueError:
                    pass

        raise ValueError(f"MenuSection with id '{menu_section_id}' is not found")

    def add_menu_item(self, restaurant_id: str, request: MenuItemCreate) -> MenuItem:
        with self.repository.lock():
            restaurants = self.repository.get_all_restaurants()
            restaurant = self._find_restaurant(restaurants, restaurant_id)

            menu_section = self._get_or_create_uncategorized_section(restaurant)
            new_menu_item = MenuItem(**request.model_dump())

            if menu_section.hasMenuItem is None:
                menu_section.hasMenuItem = [new_menu_item]
            elif isinstance(menu_section.hasMenuItem, list):
                menu_section.hasMenuItem.append(new_menu_item)
            else:
                menu_section.hasMenuItem = [menu_section.hasMenuItem, new_menu_item]

            self.repository.save_restaurants(restaurants)

        return new_menu_item

    def update_menu_item(self, restaurant_id: str, menu_item_id: str, request: MenuItemUpdate) -> MenuItem:
        with self.repository.lock():
            restaurants = self.repository.get_all_restaurants()
            restaurant = self._find_restaurant(restaurants, restaurant_id)

            if restaurant.hasMenu is None:
                raise ValueError(f"MenuItem with id '{menu_item_id}' is not found")

            _, menu_item = self._find_menu_item(restaurant.hasMenu.hasMenuSection, menu_item_id,)

            update_data = request.model_dump(exclude_unset=True)

            updated_menu_item = MenuItem.model_validate({**menu_item.model_dump(), **update_data,})

            for field in request.model_fields_set:
                setattr(menu_item, field, getattr(updated_menu_item, field))

            self.repository.save_restaurants(restaurants)

        return menu_item


    def delete_menu_item(self, restaurant_id: str, menu_item_id: str) -> None:
        with self.repository.lock():
            restaurants = self.repository.get_all_restaurants()
            restaurant = self._find_restaurant(restaurants, restaurant_id)

            if restaurant.hasMenu is None:
                raise ValueError(f"MenuItem with id '{menu_item_id}' is not found")

            menu_section, menu_item = self._find_menu_item(restaurant.hasMenu.hasMenuSection, menu_item_id)
            menu_items = (menu_section.hasMenuItem if isinstance(menu_section.hasMenuItem, list) else [menu_section.hasMenuItem])
            menu_items.remove(menu_item)
            menu_section.hasMenuItem = menu_items

            self.repository.save_restaurants(restaurants)

    def _get_or_create_uncategorized_section(self, restaurant: Restaurant) -> MenuSection:

        if restaurant.hasMenu is None:
            uncategorized_section = MenuSection(id=UNCATEGORIZED_MENU_SECTION_ID, name=UNCATEGORIZED_MENU_SECTION_NAME, description="", hasMenuItem=[])

            restaurant.hasMenu = Menu(hasMenuSection=[uncategorized_section])

            return uncategorized_section

        menu_sections = (restaurant.hasMenu.hasMenuSection if isinstance(restaurant.hasMenu.hasMenuSection, list) else [restaurant.hasMenu.hasMenuSection])

        for section in menu_sections:
            if section.id == UNCATEGORIZED_MENU_SECTION_ID:
                return section

        uncategorized_section = MenuSection(id=UNCATEGORIZED_MENU_SECTION_ID, name=UNCATEGORIZED_MENU_SECTION_NAME, description="", hasMenuItem=[])

        menu_sections.append(uncategorized_section)
        restaurant.hasMenu.hasMenuSection = menu_sections

        return uncategorized_section


    def _find_menu_item(self,  menu_sections: MenuSection | list[MenuSection], menu_item_id: str) -> tuple[MenuSection, MenuItem]:

        section_list = (menu_sections if isinstance(menu_sections, list) else [menu_sections])

        for section in section_list:
            if section.hasMenuItem is not None:
                menu_items = (section.hasMenuItem if isinstance(section.hasMenuItem, list) else [section.hasMenuItem])

                for item in menu_items:
                    if item.id == menu_item_id:
                        return section, item

            if section.hasMenuSection is not None:
                try:
                    return self._find_menu_item(section.hasMenuSection, menu_item_id)
                except ValueError:
                    pass

        raise ValueError(f"MenuItem with id '{menu_item_id}' is not found")

