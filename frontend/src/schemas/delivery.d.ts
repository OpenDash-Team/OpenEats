interface Delivery {
    id: string;
    orderId: string;
    restaurantId: string;
    driverId: string | null;
    status: 'pending' | 'assigned' | 'picked_up' | 'delivered' | 'cancelled';
    createdAt: string;
}
