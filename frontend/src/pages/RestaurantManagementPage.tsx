import { Badge, Tab, Tabs } from "react-bootstrap";
import UserPageLayout from "../components/shared/UserPageLayout";
import { useEffect, useState } from "react";
import GeneralManagement from "../components/restaurant_management_page/GeneralManagement";
import MenuManagement from "../components/restaurant_management_page/MenuManagement";
import OrderManagement from "../components/restaurant_management_page/OrderManagement";
import { fetchRestaurantDetails } from "../api/fetchRestaurantDetails";
import { updateRestaurantStatus } from "../api/updateRestaurantStatus";

interface RestaurantManagementPageProps {
    restaurantId: string;
}

const RestaurantManagementPage = ({ restaurantId }: RestaurantManagementPageProps) => {
    const [activeTab, setActiveTab] = useState<string>("details")
    const [restaurant, setRestaurant] = useState<Restaurant | null>(null);
    const [error, setError] = useState("");
    const [statusBusy, setStatusBusy] = useState(false);

    useEffect(() => {
        fetchRestaurantDetails(restaurantId).then(setRestaurant).catch((cause) => setError(cause instanceof Error ? cause.message : "Could not load restaurant"));
    }, [restaurantId]);

    const toggleStatus = async () => {
        if (!restaurant || statusBusy) return;
        setStatusBusy(true);
        setError("");
        try {
            setRestaurant(await updateRestaurantStatus(restaurant.id, restaurant.isActive === false));
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : "Could not change restaurant status");
        } finally {
            setStatusBusy(false);
        }
    };

    return (
        <UserPageLayout className="gap-4 pt-5">
            <div className="d-flex align-items-center gap-3">
                <p className="fs-4 fw-bold m-0">{restaurant?.name ?? "Restaurant"}</p>
                {restaurant &&
                <Badge bg={restaurant.isActive === false ? "danger" : "success"}>
                    {restaurant.isActive === false ? "Deactivated" : "Active"}
                </Badge>
                }
            </div>
            {error && <p role="alert" className="text-danger">{error}</p>}
            {!restaurant && !error && <p>Loading...</p>}

            {restaurant && <Tabs
                activeKey={activeTab}
                onSelect={(key) => setActiveTab(key!)}
            >
                <Tab eventKey="details" title="Details">
                    <GeneralManagement restaurant={restaurant} onSaved={setRestaurant} statusBusy={statusBusy} onToggleStatus={toggleStatus} />
                </Tab>

                <Tab eventKey="menu" title="Menu">
                    <fieldset disabled={restaurant.isActive === false || statusBusy}>
                        <MenuManagement restaurant={restaurant} onChanged={setRestaurant} />
                    </fieldset>
                </Tab>

                <Tab eventKey="orders" title="Orders" mountOnEnter>
                    <OrderManagement restaurantId={restaurant.id} disabled={restaurant.isActive === false || statusBusy} />
                </Tab>

            </Tabs>}
        </UserPageLayout>
    );
}

export default RestaurantManagementPage
