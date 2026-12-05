import { request } from './request'

export async function fetchManagedRestaurants(): Promise<Restaurant[]> {
    return request<Restaurant[]>('/restaurants/me');
}
