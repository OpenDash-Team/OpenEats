import { useEffect, useState } from 'react'
import { Button, Container } from 'react-bootstrap'
import { fetchRestaurantOrders } from '../../api/fetchRestaurantOrders'
import RestaurantOrderCard from './RestaurantOrderCard'

interface OrderManagementProps {
    restaurantId: string;
    disabled: boolean;
}

const OrderManagement = ({ restaurantId, disabled }: OrderManagementProps) => {
    const [orders, setOrders] = useState<Order[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [refresh, setRefresh] = useState(0);

    useEffect(() => {
        let active = true;
        setLoading(true);
        setError('');
        fetchRestaurantOrders(restaurantId).then((result) => {
            if (active) setOrders(result);
        }).catch((cause) => {
            if (active) setError(cause instanceof Error ? cause.message : 'Could not load orders.');
        }).finally(() => {
            if (active) setLoading(false);
        });
        return () => { active = false; };
    }, [restaurantId, refresh]);

    const refreshOrders = () => setRefresh((current) => current + 1);

    return (
        <Container className="d-flex flex-column gap-3" style={{ maxWidth: '600px' }}>
            <div className="d-flex justify-content-between align-items-center">
                <h2 className="fs-5 mb-0">Orders</h2>
                <Button variant="outline-secondary" size="sm" disabled={loading} onClick={refreshOrders}>Refresh</Button>
            </div>
            {loading && <p>Loading orders...</p>}
            {error && <p role="alert" className="text-danger">Could not load orders: {error}</p>}
            {!loading && !error && orders.length === 0 && <p className="text-secondary">No orders yet.</p>}
            {!loading && !error && [...orders].sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()).map((order) => (
                <RestaurantOrderCard key={order.id} order={order} disabled={disabled} onUpdated={(updated) => setOrders((current) => current.map((item) => item.id === updated.id ? updated : item))} onRefresh={refreshOrders} />
            ))}
        </Container>
    );
};

export default OrderManagement
