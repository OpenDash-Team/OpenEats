import { Navigate, useOutletContext } from "react-router-dom"
import { CustomerRole } from '../schemas/customerRole'
import DiscoverPage from "./DiscoverPage"
import RestaurantSelectPage from "./RestaurantSelectPage"

const IndexPage = () => {
    const user = useOutletContext<Customer>()
    if (user.role === CustomerRole.OWNER || user.role === CustomerRole.ADMIN) {
        return <RestaurantSelectPage />
    } 

    else if (user.role === CustomerRole.CUSTOMER) {
        return <DiscoverPage />
    }

    else {
        return <Navigate to="/login" replace />
    }
}

export default IndexPage
