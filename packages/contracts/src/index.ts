export type Role = 'passenger' | 'driver' | 'admin'
export type User = { id: string; email: string; full_name: string; phone: string | null; roles: Role[]; is_active: boolean; is_simulated: boolean; created_at: string }
export type Tokens = { access_token: string; refresh_token: string; token_type: 'bearer'; user: User }
export type Register = { email: string; password: string; full_name: string; roles: Role[] }
export type Login = { email: string; password: string }
export type ProfilePatch = { full_name?: string; phone?: string | null }
export type Position = { label: string; latitude: number; longitude: number; source: 'manual' | 'simulated' }
export type Quote = { id: string; origin: Position; destination: Position; route: { provider: string; distance_m: number; duration_s: number; geometry: { type: string; coordinates: number[][] }; steps: { road: string; distance_m: number }[]; kind: 'calculated_osm_osrm'; duration_source: 'routing_fallback'; model_version: null; fallback_reason: string }; pricing: { version: string; base_mad: number; distance_mad: number; duration_mad: number; total_mad: number; currency: 'MAD'; kind: 'non_official_estimate' }; created_at: string; valid_until: string }
export type RideStatus = 'requested' | 'accepted' | 'driver_arrived' | 'in_progress' | 'completed' | 'cancelled'
export type Ride = { id: string; status: RideStatus; passenger_id: string; driver_id: string | null; driver_name: string | null; driver_is_simulated: boolean | null; vehicle_id: string | null; quote: Quote; created_at: string; accepted_at: string | null; arrived_at: string | null; started_at: string | null; completed_at: string | null; cancelled_at: string | null; cancellation_reason: string | null; events: { from_status: RideStatus | null; to_status: RideStatus; reason: string | null; created_at: string }[] }
export type Vehicle = { id: string; driver_id: string; plate: string; make: string; model: string; seats: number; is_active: boolean }
export type Availability = { is_available: boolean; vehicle_id: string | null; latitude: number | null; longitude: number | null; position_source: 'manual' | 'simulated' | null }
export type CarpoolBookingStatus = 'requested' | 'accepted' | 'refused' | 'cancelled'
export type CarpoolBooking = { id: string; trip_id: string; passenger_id: string; passenger_name: string; status: CarpoolBookingStatus; created_at: string; decided_at: string | null; cancelled_at: string | null; cancellation_reason: string | null; events: { action: string; reason: string | null; created_at: string }[] }
export type CarpoolTrip = { id: string; driver_id: string; driver_name: string; driver_is_simulated: boolean; vehicle: Pick<Vehicle, 'id' | 'make' | 'model' | 'plate' | 'seats'>; origin: Position; destination: Position; departure_at: string; seats_total: number; seats_accepted: number; seats_remaining: number; cost_share: { estimated_cost_mad: number; contribution_mad: number; maximum_contribution_mad: number; version: string; currency: 'MAD'; cost_source: 'driver_declared'; kind: 'cost_share_not_fare' }; conditions: string; status: 'published' | 'cancelled'; created_at: string; cancelled_at: string | null; bookings: CarpoolBooking[]; events: { action: string; reason: string | null; created_at: string }[] }
export type CarpoolPublish = { origin: Position; destination: Position; departure_local: string; seats: number; vehicle_id: string; estimated_cost_mad: number; contribution_mad: number; conditions: string }
export type CarpoolSearch = { origin_latitude: number; origin_longitude: number; destination_latitude: number; destination_longitude: number; radius_m: number; departure_day?: string; departure_after_local?: string }
export class ApiError extends Error { status: number; constructor(status: number, message: string) { super(message); this.status = status } }
export function createApi(baseUrl: string) {
  const base = baseUrl.replace(/\/$/, '')
  async function request<T>(path: string, method = 'GET', body?: unknown, accessToken?: string): Promise<T> {
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 20000)
    try {
      const response = await fetch(`${base}${path}`, { method,
        headers: { ...(body === undefined ? {} : { 'Content-Type': 'application/json' }), ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}) },
        body: body === undefined ? undefined : JSON.stringify(body), signal: controller.signal })
      if (!response.ok) {
        const payload = await response.json().catch(() => ({})) as { detail?: string | Array<{ msg: string }> }
        const detail = Array.isArray(payload.detail) ? payload.detail.map(item => item.msg).join(', ') : payload.detail
        throw new ApiError(response.status, detail || `Erreur HTTP ${response.status}`)
      }
      return response.status === 204 ? undefined as T : await response.json() as T
    } catch (error) {
      if (error instanceof ApiError) throw error
      throw new ApiError(0, error instanceof Error && error.name === 'AbortError' ? 'Délai de connexion dépassé' : 'API inaccessible')
    } finally { clearTimeout(timeout) }
  }
  return { health: () => request<{ status: string; database: string }>('/health'),
    register: (data: Register) => request<Tokens>('/auth/register', 'POST', data),
    login: (data: Login) => request<Tokens>('/auth/login', 'POST', data),
    refresh: (refresh_token: string) => request<Tokens>('/auth/refresh', 'POST', { refresh_token }),
    logout: (refresh_token: string, access: string) => request<void>('/auth/logout', 'POST', { refresh_token }, access),
    me: (access: string) => request<User>('/me', 'GET', undefined, access),
    profile: (data: ProfilePatch, access: string) => request<User>('/me/profile', 'PATCH', data, access),
    driver: (access: string) => request<{ message: string; user_id: string }>('/driver/portal', 'GET', undefined, access),
    adminUsers: (access: string) => request<User[]>('/admin/users', 'GET', undefined, access),
    markSimulated: (id: string, is_simulated: boolean, access: string) => request<{ user_id: string; is_simulated: boolean }>(`/admin/users/${id}/simulation`, 'PATCH', { is_simulated }, access),
    createVehicle: (data: { plate: string; make: string; model: string; seats: number }, access: string) => request<Vehicle>('/vehicles', 'POST', data, access),
    vehicles: (access: string) => request<Vehicle[]>('/vehicles/me', 'GET', undefined, access),
    availability: (access: string) => request<Availability>('/driver/availability', 'GET', undefined, access),
    setAvailability: (data: { is_available: boolean; vehicle_id: string | null; latitude: number | null; longitude: number | null; position_source: 'manual' | 'simulated' | null }, access: string) => request<Availability>('/driver/availability', 'PUT', data, access),
    createQuote: (data: { origin: Position; destination: Position }, access: string) => request<Quote>('/quotes', 'POST', data, access),
    requestRide: (quote_id: string, access: string) => request<Ride>('/rides', 'POST', { quote_id }, access),
    rides: (access: string) => request<Ride[]>('/rides', 'GET', undefined, access),
    availableRides: (access: string) => request<Ride[]>('/rides/available', 'GET', undefined, access),
    ride: (id: string, access: string) => request<Ride>(`/rides/${id}`, 'GET', undefined, access),
    acceptRide: (id: string, access: string) => request<Ride>(`/rides/${id}/accept`, 'POST', {}, access),
    arriveRide: (id: string, access: string) => request<Ride>(`/rides/${id}/arrive`, 'POST', {}, access),
    startRide: (id: string, access: string) => request<Ride>(`/rides/${id}/start`, 'POST', {}, access),
    completeRide: (id: string, access: string) => request<Ride>(`/rides/${id}/complete`, 'POST', {}, access),
    cancelRide: (id: string, reason: string, access: string) => request<Ride>(`/rides/${id}/cancel`, 'POST', { reason }, access),
    publishCarpool: (data: CarpoolPublish, access: string) => request<CarpoolTrip>('/carpools', 'POST', data, access),
    searchCarpools: (data: CarpoolSearch, access: string) => request<CarpoolTrip[]>(`/carpools/search?${new URLSearchParams(Object.entries(data).map(([key, value]) => [key, String(value)])).toString()}`, 'GET', undefined, access),
    myCarpools: (access: string) => request<CarpoolTrip[]>('/carpools/mine', 'GET', undefined, access),
    myCarpoolBookings: (access: string) => request<CarpoolTrip[]>('/carpools/bookings/mine', 'GET', undefined, access),
    carpool: (id: string, access: string) => request<CarpoolTrip>(`/carpools/${id}`, 'GET', undefined, access),
    requestCarpool: (id: string, access: string) => request<CarpoolBooking>(`/carpools/${id}/bookings`, 'POST', {}, access),
    cancelCarpool: (id: string, reason: string, access: string) => request<CarpoolTrip>(`/carpools/${id}/cancel`, 'POST', { reason }, access),
    acceptCarpoolBooking: (id: string, access: string) => request<CarpoolBooking>(`/carpool-bookings/${id}/accept`, 'POST', {}, access),
    refuseCarpoolBooking: (id: string, access: string) => request<CarpoolBooking>(`/carpool-bookings/${id}/refuse`, 'POST', {}, access),
    cancelCarpoolBooking: (id: string, reason: string, access: string) => request<CarpoolBooking>(`/carpool-bookings/${id}/cancel`, 'POST', { reason }, access) }
}
