import { request } from './request'

export async function fetchDriver(driverId: string): Promise<Driver> {
    return request<Driver>(`/drivers/${encodeURIComponent(driverId)}`);
}
