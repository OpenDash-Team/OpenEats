import { request } from './request'

export async function updateRestaurantStatus(restaurantId: string, isActive: boolean): Promise<Restaurant> {
    return request<Restaurant>(`/restaurants/${encodeURIComponent(restaurantId)}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ isActive }),
    });
}
