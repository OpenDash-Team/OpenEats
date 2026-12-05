import { request } from './request'

export async function fetchRestaurantOrders(restaurantId: string): Promise<Order[]> {
    return request<Order[]>(`/restaurants/${encodeURIComponent(restaurantId)}/orders`);
}
