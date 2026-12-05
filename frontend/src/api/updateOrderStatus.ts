import { request } from './request'

export async function updateOrderStatus(orderId: string, status: 'preparing' | 'ready_for_delivery'): Promise<Order> {
    return request<Order>(`/orders/${encodeURIComponent(orderId)}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
    });
}
