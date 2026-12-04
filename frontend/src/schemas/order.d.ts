interface Order {
    id: string;
    customerId: string;
    restaurantId: string;
    cartId: string;
    items: OrderItem[];
    currency: string;
    subtotal: string;
    total: string;
    deliveryAddress: string;
    createdAt: string;
    status: "placed" | "preparing" | "ready" | "ready_for_delivery" | "out_for_delivery" | "delivered" | "cancelled";
}
