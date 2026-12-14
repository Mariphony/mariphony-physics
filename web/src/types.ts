export type Workspace = 'tank' | 'particle' | 'acidification'
export type RiskScore = 'SAFE' | 'CAUTION' | 'SEVERE_ARTIFACT'
export type BoundaryCondition = 'rigid_all_walls' | 'pressure_release_surface'

export interface AbsorptionRequest {
  temperature_c: number
  salinity_psu: number
  depth_m: number
  baseline_ph: number
  target_ph: number
  frequency_min_hz: number
  frequency_max_hz: number
  point_count: number
}

export interface AbsorptionResponse {
  sound_speed_m_s: number
  frequency_hz: number[]
  baseline_absorption_db_per_km: number[]
  target_absorption_db_per_km: number[]
  target_minus_baseline_db_per_km: number[]
  low_frequency_range_increase_percent: number
  range_gain_reference_frequency_hz: number
}

export interface ParticleFieldRequest {
  frequency_hz: number
  source_pressure_pa_at_reference: number
  reference_distance_m: number
  range_min_m: number
  range_max_m: number
  temperature_c: number
  salinity_psu: number
  depth_m: number
  density_kg_m3: number
  point_count: number
}

export interface ParticleFieldResponse {
  sound_speed_m_s: number
  frequency_hz: number
  distance_m: number[]
  kr: number[]
  pressure_pa: number[]
  particle_velocity_m_s: number[]
  particle_acceleration_m_s2: number[]
  near_field_boost_ratio_approx: number[]
  velocity_boost_ratio: number[]
}

export interface TankModesRequest {
  length_m: number
  width_m: number
  height_m: number
  water_depth_m: number
  boundary_condition: BoundaryCondition
  target_frequency_hz: number
  temperature_c: number
  salinity_psu: number
  density_kg_m3: number
  reverberation_time_s: number
  max_mode_order: number
  grid_resolution: number
}

export interface TankMode {
  nx: number
  ny: number
  nz: number
  frequency_hz: number
}

export interface StandingWaveSlice {
  x_m: number[]
  y_m: number[]
  z_m: number
  pressure_norm: number[][]
  particle_motion_norm: number[][]
  particle_motion_x_norm: number[][]
  particle_motion_y_norm: number[][]
  particle_motion_z_norm: number[][]
}

export interface TankModesResponse {
  sound_speed_m_s: number
  boundary_condition: BoundaryCondition
  target_frequency_hz: number
  schroeder_cutoff_hz: number
  risk_score: RiskScore
  nearest_mode: TankMode
  relative_detuning: number
  modes: TankMode[]
  standing_wave_slice: StandingWaveSlice
}
