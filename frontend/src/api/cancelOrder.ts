import { request } from './request'

export async function cancelOrder(orderId: string, reason?: string): Promise<Order> {
    return request<Order>(`/orders/${encodeURIComponent(orderId)}/cancel`, {
        method: 'POST',
        ...(reason !== undefined && {
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reason }),
        }),
    });
}
