import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpClient, HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { Observable, map, switchMap, tap } from 'rxjs';

const TOKEN_KEY = 'urbanmove-token';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [FormsModule],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  private http = inject(HttpClient);
  private readonly api = {
    availability: 'http://localhost:8002',
    profiles: 'http://localhost:8008',
    identity: 'http://localhost:8009',
    zones: 'http://localhost:8010',
    reservations: 'http://localhost:8011',
    rides: 'http://localhost:8012',
  };

  token = signal<string | null>(this.readToken());
  me = signal<any | null>(null);
  profile = signal<any | null>(null);
  zones = signal<any[]>([]);
  vehicles = signal<any[]>([]);
  reservation = signal<any | null>(null);
  ride = signal<any | null>(null);
  lastRide = signal<any | null>(null);
  error = signal<string | null>(null);
  info = signal<string | null>(null);
  busy = computed(() => this.reservation() !== null || this.ride() !== null);

  authMode: 'login' | 'register' = 'login';
  login = { email: '', password: '' };
  register = { email: '', password: '', name: '', phone: '', preferred_vehicle_type: '' };
  filter = { zone_id: '', vehicle_type: '' };
  destination = 'ZONA-1';

  ngOnInit(): void {
    this.loadZones();
    if (this.token()) {
      this.loadSession();
    }
  }

  // ---------- Sesión ----------

  doLogin(): void {
    this.clearMessages();
    this.requestToken(this.login.email, this.login.password).subscribe({
      next: () => this.loadSession(),
      error: (e) => this.showError(e),
    });
  }

  doRegister(): void {
    this.clearMessages();
    const { email, password, name, phone, preferred_vehicle_type } = this.register;
    this.http
      .post<any>(`${this.api.identity}/auth/register`, { email, password })
      .pipe(
        switchMap((account) =>
          this.requestToken(email, password).pipe(
            switchMap(() =>
              this.http.post(`${this.api.profiles}/profiles`, {
                user_id: account.user_id,
                email,
                name,
                phone,
                preferred_vehicle_type: preferred_vehicle_type || null,
              }),
            ),
          ),
        ),
      )
      .subscribe({
        next: () => {
          this.info.set('Cuenta creada. ¡Bienvenido/a a UrbanMove!');
          this.loadSession();
        },
        error: (e) => {
          this.logout();
          this.showError(e);
        },
      });
  }

  logout(): void {
    try {
      localStorage.removeItem(TOKEN_KEY);
    } catch {}
    this.token.set(null);
    this.me.set(null);
    this.profile.set(null);
    this.reservation.set(null);
    this.ride.set(null);
    this.lastRide.set(null);
    this.clearMessages();
  }

  private requestToken(email: string, password: string): Observable<void> {
    return this.http.post<any>(`${this.api.identity}/auth/login`, { email, password }).pipe(
      tap((response) => this.saveToken(response.access_token)),
      map(() => undefined),
    );
  }

  private loadSession(): void {
    this.http.get<any>(`${this.api.identity}/auth/me`, { headers: this.auth() }).subscribe({
      next: (me) => {
        this.me.set(me);
        this.loadProfile(me.user_id);
        this.loadAll();
      },
      error: () => this.logout(),
    });
  }

  private loadProfile(userId: string): void {
    this.http.get<any>(`${this.api.profiles}/profiles/${userId}`).subscribe({
      next: (profile) => this.profile.set(profile),
      error: () => this.profile.set(null),
    });
  }

  // ---------- Datos ----------

  loadAll(): void {
    this.loadVehicles();
    this.loadReservation();
    this.loadRide();
  }

  loadZones(): void {
    this.http.get<any[]>(`${this.api.zones}/zones`).subscribe({
      next: (zones) => this.zones.set(zones),
      error: () => this.zones.set([]),
    });
  }

  loadVehicles(): void {
    const params: Record<string, string> = {};
    if (this.filter.zone_id) params['zone_id'] = this.filter.zone_id;
    if (this.filter.vehicle_type) params['vehicle_type'] = this.filter.vehicle_type;
    this.http.get<any[]>(`${this.api.availability}/availability`, { params }).subscribe({
      next: (vehicles) => this.vehicles.set(vehicles),
      error: (e) => {
        this.vehicles.set([]);
        this.showError(e);
      },
    });
  }

  private loadReservation(): void {
    this.http
      .get<any>(`${this.api.reservations}/reservations/active`, { headers: this.auth() })
      .subscribe({
        next: (reservation) => this.reservation.set(reservation),
        error: (e) => this.ignoreNotFound(e, () => this.reservation.set(null)),
      });
  }

  private loadRide(): void {
    this.http.get<any>(`${this.api.rides}/rides/active`, { headers: this.auth() }).subscribe({
      next: (ride) => this.ride.set(ride),
      error: (e) => this.ignoreNotFound(e, () => this.ride.set(null)),
    });
  }

  // ---------- Reservas ----------

  reserve(vehicleId: string): void {
    const url = `${this.api.reservations}/reservations`;
    this.send(url, { vehicle_id: vehicleId }, 'Vehículo reservado. Confírmalo antes de que caduque.');
  }

  confirmReservation(): void {
    const url = `${this.api.reservations}/reservations/${this.reservation().reservation_id}/confirm`;
    this.send(url, {}, 'Reserva confirmada. Ya puedes iniciar el viaje.');
  }

  cancelReservation(): void {
    const url = `${this.api.reservations}/reservations/${this.reservation().reservation_id}/cancel`;
    this.send(url, {}, 'Reserva cancelada.');
  }

  // ---------- Viajes ----------

  startFromReservation(): void {
    const { vehicle_id, reservation_id } = this.reservation();
    this.send(`${this.api.rides}/rides`, { vehicle_id, reservation_id }, '¡Buen viaje!');
  }

  rideNow(vehicleId: string): void {
    this.send(`${this.api.rides}/rides`, { vehicle_id: vehicleId }, '¡Buen viaje!');
  }

  finishRide(): void {
    this.clearMessages();
    const url = `${this.api.rides}/rides/${this.ride().ride_id}/finish`;
    const body = { destination_zone_id: this.destination };
    this.http.post<any>(url, body, { headers: this.auth() }).subscribe({
      next: (ride) => {
        this.lastRide.set(ride);
        this.info.set(`Viaje finalizado: ${ride.duration_minutes} min · ${this.euros(ride.cost)}`);
        this.loadAll();
      },
      error: (e) => this.showError(e),
    });
  }

  // ---------- Utilidades ----------

  zoneName(zoneId: string | null): string {
    const zone = this.zones().find((z) => z.zone_id === zoneId);
    return zone ? `${zoneId} · ${zone.name}` : zoneId ?? '—';
  }

  time(iso: string | null): string {
    if (!iso) return '—';
    const utc = /[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`;
    return new Date(utc).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' });
  }

  euros(value: number | null): string {
    return value === null ? '—' : `${value.toFixed(2).replace('.', ',')} €`;
  }

  private send(url: string, body: object, success: string): void {
    this.clearMessages();
    this.http.post(url, body, { headers: this.auth() }).subscribe({
      next: () => {
        this.info.set(success);
        this.loadAll();
      },
      error: (e) => {
        this.showError(e);
        this.loadAll();
      },
    });
  }

  private auth(): HttpHeaders {
    return new HttpHeaders({ Authorization: `Bearer ${this.token()}` });
  }

  private ignoreNotFound(e: HttpErrorResponse, onNotFound: () => void): void {
    if (e.status === 404) {
      onNotFound();
    } else {
      this.showError(e);
    }
  }

  private showError(e: HttpErrorResponse): void {
    const detail = e.error?.detail;
    if (e.status === 0) {
      this.error.set('No se puede conectar con el servicio. Inténtalo de nuevo en unos segundos.');
    } else if (Array.isArray(detail)) {
      this.error.set(detail.map((d: any) => `${d.loc?.at(-1)}: ${d.msg}`).join(' · '));
    } else {
      this.error.set(detail ?? `Error ${e.status}`);
    }
  }

  private clearMessages(): void {
    this.error.set(null);
    this.info.set(null);
  }

  private saveToken(token: string): void {
    this.token.set(token);
    try {
      localStorage.setItem(TOKEN_KEY, token);
    } catch {}
  }

  private readToken(): string | null {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  }
}
