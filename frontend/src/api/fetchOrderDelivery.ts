import { request } from './request'

export async function fetchOrderDelivery(orderId: string): Promise<Delivery> {
    return request<Delivery>(`/orders/${encodeURIComponent(orderId)}/delivery`);
}
