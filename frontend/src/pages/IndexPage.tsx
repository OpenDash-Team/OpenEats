import { Navigate, useOutletContext } from "react-router-dom"
import { CustomerRole } from '../schemas/customerRole'
import CreateRestaurantPage from "./CreateRestaurantPage"
import DiscoverPage from "./DiscoverPage"
import RestaurantManagementPage from "./RestaurantManagementPage"
import RestaurantSelectPage from "./RestaurantSelectPage"

const IndexPage = () => {
    const user = useOutletContext<Customer>()
    const restaurantId = localStorage.getItem("restaurantId") ?? ""

    if (user.role === CustomerRole.OWNER || user.role === CustomerRole.ADMIN) {
        if (!restaurantId) {
            return <RestaurantSelectPage />
        }
        else if (restaurantId === "new") {
            return <CreateRestaurantPage />
        }
        else {
            return <RestaurantManagementPage restaurantId={restaurantId} />
        }
    } 

    else if (user.role === CustomerRole.CUSTOMER) {
        return <DiscoverPage />
    }

    else {
        return <Navigate to="/login" replace />
    }
}

export default IndexPage
