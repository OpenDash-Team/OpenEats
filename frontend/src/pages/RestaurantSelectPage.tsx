import { Container } from "react-bootstrap"
import RestaurantCard from "../components/discover_page/RestaurantCard"
import NewRestaurantCard from "../components/restaurant_select_page/NewRestaurantCard";
import { useEffect, useState } from "react";
import { useNavigate, useOutletContext } from "react-router-dom";
import { CustomerRole } from "../schemas/customerRole";
import { fetchManagedRestaurants } from "../api/fetchManagedRestaurants";

import UserPageLayout from '../components/shared/UserPageLayout'

const RestaurantSelectPage = () => {
    const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
    const [error, setError] = useState("");
    const navigate = useNavigate();
    const user = useOutletContext<Customer>();

    useEffect(() => {
        fetchManagedRestaurants().then(setRestaurants).catch((cause) => setError(cause instanceof Error ? cause.message : "Could not load restaurants"));
    }, []);

    const newRestaurant = () => {
        navigate("/restaurants/new")
    }

    const selectRestaurant = (restaurantId: string) => {
        navigate(`/restaurants/${encodeURIComponent(restaurantId)}`)
    }

    return (
        <UserPageLayout>
            <Container className="d-flex flex-column align-items-center gap-4 mt-4">
                <Container>
                    <h2>Select Your Restaurant</h2>
                    <p className="text-secondary-emphasis">{restaurants.length} restaurants available</p>
                </Container>

                <Container className="d-flex flex-wrap gap-4 card-grid">
                    {user.role === CustomerRole.OWNER && <NewRestaurantCard onClick={() => { newRestaurant() }} />}
                    {restaurants.map((restaurant) => <RestaurantCard key={restaurant.id} title={restaurant.name} description={restaurant.description} onClick={() => selectRestaurant(restaurant.id)} />)}
                </Container>
                {error && <p role="alert" className="text-danger">{error}</p>}
            </Container>
        </UserPageLayout>
    )
}

export default RestaurantSelectPage
