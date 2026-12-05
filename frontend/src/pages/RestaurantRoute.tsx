import { useEffect, useState } from 'react'
import { Navigate, useOutletContext, useParams } from 'react-router-dom'
import { CustomerRole } from '../schemas/customerRole'
import { fetchManagedRestaurants } from '../api/fetchManagedRestaurants'
import RestaurantManagementPage from './RestaurantManagementPage'
import RestaurantPage from './RestaurantPage'

const RestaurantRoute = () => {
    const user = useOutletContext<Customer>();
    const { restaurantId } = useParams();
    const [access, setAccess] = useState<{ restaurantId: string; status: 'allowed' | 'denied' | 'error' } | null>(null);

    useEffect(() => {
        if (user.role !== CustomerRole.OWNER || !restaurantId) return;
        let active = true;
        fetchManagedRestaurants().then((restaurants) => {
            if (active) setAccess({ restaurantId, status: restaurants.some((restaurant) => restaurant.id === restaurantId) ? 'allowed' : 'denied' });
        }).catch(() => {
            if (active) setAccess({ restaurantId, status: 'error' });
        });
        return () => { active = false; };
    }, [restaurantId, user.role]);

    if (!restaurantId) return null;
    if (user.role === CustomerRole.OWNER) {
        if (access?.restaurantId !== restaurantId) return <p>Loading...</p>;
        if (access.status === 'denied') return <Navigate to="/" replace />;
        if (access.status === 'error') return <p role="alert">Could not check restaurant access. Please try again.</p>;
    }
    return user.role === CustomerRole.CUSTOMER
        ? <RestaurantPage />
        : <RestaurantManagementPage restaurantId={restaurantId} />;
}

export default RestaurantRoute
