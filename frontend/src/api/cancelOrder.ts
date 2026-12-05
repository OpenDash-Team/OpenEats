import { request } from './request'

export async function cancelOrder(orderId: string): Promise<Order> {
    return request<Order>(`/orders/${encodeURIComponent(orderId)}/cancel`, { method: 'POST' });
}
