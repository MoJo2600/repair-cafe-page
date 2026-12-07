/* eslint-disable */
/* tslint:disable */
// @ts-nocheck
/*
 * ---------------------------------------------------------------
 * ## THIS FILE WAS GENERATED VIA SWAGGER-TYPESCRIPT-API        ##
 * ##                                                           ##
 * ## AUTHOR: acacode                                           ##
 * ## SOURCE: https://github.com/acacode/swagger-typescript-api ##
 * ---------------------------------------------------------------
 */

export interface APIResponse {
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface AppConfigResponse {
  /**
   * Organisation display name
   * @maxLength 200
   * @default "Repair Café"
   */
  org_name?: string;
  /**
   * Organisation website URL printed on the label
   * @maxLength 200
   * @default ""
   */
  org_website?: string;
  /**
   * Browser-facing application URL from the PUBLIC_URL environment variable (read-only); used for QR codes on labels and SSO redirects
   * @default ""
   */
  public_url?: string;
  /**
   * Whether completed devices can be tracked until customer pickup
   * @default false
   */
  repair_handover_enabled?: boolean;
}

export interface AppConfigUpdate {
  /**
   * Organisation display name
   * @maxLength 200
   * @default null
   */
  org_name?: string | null;
  /**
   * Organisation website URL printed on the label
   * @maxLength 200
   * @default null
   */
  org_website?: string | null;
  /**
   * Whether completed devices can be tracked until customer pickup
   * @default null
   */
  repair_handover_enabled?: boolean | null;
}

export interface AuthConfigResponse {
  oidc_enabled: boolean;
  org_name: string;
}

export interface AuthResponse {
  data?: UserResponse | null;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface CustomerCreate {
  /**
   * @format email
   * @maxLength 100
   * @default null
   */
  email?: string | null;
  /**
   * @minLength 1
   * @maxLength 100
   */
  nachname: string;
  /**
   * @maxLength 40
   * @default null
   */
  telefon?: string | null;
  /**
   * @minLength 1
   * @maxLength 100
   */
  vorname: string;
}

export interface CustomerResponse {
  /** @format date-time */
  created_at: string;
  /** @default null */
  email?: string | null;
  id: number;
  nachname: string;
  /** @default null */
  telefon?: string | null;
  vorname: string;
}

export interface CustomerSearchResponse {
  data: CustomerResponse[];
  /** Response status (done, error) */
  reply: string;
}

export interface CustomerSingleResponse {
  data: CustomerResponse;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface CustomerWithRepairCountResponse {
  /** @format date-time */
  created_at: string;
  /** @default null */
  email?: string | null;
  id: number;
  nachname: string;
  /**
   * Number of repairs for this customer
   * @default 0
   */
  repair_count?: number;
  /** @default null */
  telefon?: string | null;
  vorname: string;
}

export interface DocumentBlankPrintRequest {
  version_id: number;
}

export interface DocumentRenderContext {
  /** @format date */
  datum: string;
  /**
   * @maxLength 400
   * @default null
   */
  defekt_besch?: string | null;
  /**
   * @format email
   * @maxLength 100
   * @default null
   */
  email?: string | null;
  /**
   * @minLength 1
   * @maxLength 100
   */
  geraet_art: string;
  /**
   * @minLength 1
   * @maxLength 100
   */
  nachname: string;
  /**
   * @maxLength 100
   * @default null
   */
  repair_number?: string | null;
  /**
   * @maxLength 200
   * @default null
   */
  repair_type?: string | null;
  /**
   * @maxLength 40
   * @default null
   */
  telefon?: string | null;
  /**
   * @minLength 1
   * @maxLength 100
   */
  vorname: string;
}

export interface DocumentRenderRequest {
  context?: DocumentRenderContext | null;
  /** @default null */
  repair_id?: number | null;
  /**
   * Transient PNG/JPEG data URL
   * @maxLength 1400000
   * @default null
   */
  signature?: string | null;
  version_id: number;
}

export interface DocumentTemplateListResponse {
  count: number;
  data?: DocumentTemplateResponse[];
  reply: string;
}

export interface DocumentTemplateResponse {
  active_version?: DocumentTemplateVersionResponse | null;
  /** @default null */
  active_version_id?: number | null;
  /** @format date-time */
  created_at: string;
  id: number;
  role: "disclaimer" | "cancellation";
  title: string;
  /** @format date-time */
  updated_at: string;
  versions?: DocumentTemplateVersionResponse[];
}

export interface DocumentTemplateSingleResponse {
  data: DocumentTemplateResponse;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface DocumentTemplateUpdate {
  /**
   * @minLength 1
   * @maxLength 200
   * @default null
   */
  title?: string | null;
}

export interface DocumentTemplateVersionCreate {
  /**
   * @minLength 1
   * @maxLength 250000
   */
  html: string;
}

export interface DocumentTemplateVersionResponse {
  /** @format date-time */
  created_at: string;
  /** @default null */
  created_by_id?: number | null;
  html: string;
  id: number;
  /**
   * @format date-time
   * @default null
   */
  published_at?: string | null;
  template_id: number;
  version_number: number;
}

export interface DocumentTemplateVersionSingleResponse {
  data: DocumentTemplateVersionResponse;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface DropdownConfigResponse {
  repair_type: SettingOption[];
}

export interface FeaturesResponse {
  /**
   * Whether labels can be printed
   * @default false
   */
  label_printer?: boolean;
  /**
   * Whether customer handover tracking is enabled
   * @default false
   */
  repair_handover?: boolean;
}

export interface IdResponse {
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  id: number;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface LabelPrinterSettings {
  /**
   * CUPS print server as host[:port]; empty uses the local CUPS socket
   * @maxLength 200
   * @default ""
   * @pattern ^[A-Za-z0-9_.:\[\]-]*$
   */
  cups_server?: string;
  /**
   * Show the print button and allow printing labels
   * @default false
   */
  enabled?: boolean;
  /**
   * CUPS queue name (lpstat -p)
   * @maxLength 100
   * @default "SLP650"
   * @pattern ^[A-Za-z0-9_.-]*$
   */
  printer_name?: string;
}

export interface LabelPrinterSettingsUpdate {
  /**
   * CUPS print server as host[:port]; empty uses the local CUPS socket
   * @maxLength 200
   * @default null
   * @pattern ^[A-Za-z0-9_.:\[\]-]*$
   */
  cups_server?: string | null;
  /**
   * Show the print button and allow printing labels
   * @default null
   */
  enabled?: boolean | null;
  /**
   * CUPS queue name (lpstat -p)
   * @maxLength 100
   * @default null
   * @pattern ^[A-Za-z0-9_.-]*$
   */
  printer_name?: string | null;
}

export interface LoginRequest {
  /** @minLength 1 */
  password: string;
  /**
   * @minLength 1
   * @maxLength 100
   */
  username: string;
}

export interface OidcSettingsResponse {
  /** Whether SSO login is offered right now */
  active: boolean;
  /**
   * Boolean claim granting admin rights; empty disables the mapping
   * @maxLength 100
   * @default "repaircafe_admin"
   * @pattern ^[A-Za-z0-9_.:-]*$
   */
  admin_claim?: string;
  /**
   * Client ID of the registered app
   * @maxLength 255
   * @default ""
   */
  client_id?: string;
  /** Whether a client secret is stored */
  client_secret_set: boolean;
  /**
   * Comma-separated, case-sensitive groups whose SSO login is refused
   * @maxLength 1000
   * @default ""
   */
  denied_groups?: string;
  /**
   * Offer SSO login (requires issuer, client and secret)
   * @default false
   */
  enabled?: boolean;
  /**
   * Claim with the user's groups; empty disables group checks
   * @maxLength 100
   * @default "groups"
   * @pattern ^[A-Za-z0-9_.:-]*$
   */
  groups_claim?: string;
  /**
   * Issuer URL; discovery at <issuer>/.well-known/openid-configuration
   * @maxLength 500
   * @default ""
   * @pattern ^(https?://\S+)?$
   */
  issuer?: string;
  /**
   * Claim with the six-digit PIN (when PINs come from the provider)
   * @maxLength 100
   * @default "pin_code"
   * @pattern ^[A-Za-z0-9_.:-]*$
   */
  pin_claim?: string;
  /** Redirect URI to register at the provider; empty without PUBLIC_URL */
  redirect_uri: string;
  /**
   * Space-separated scopes; must include openid
   * @maxLength 500
   * @default "openid email profile"
   */
  scopes?: string;
}

export interface OidcSettingsUpdate {
  /**
   * Boolean claim granting admin rights; empty disables the mapping
   * @maxLength 100
   * @default null
   * @pattern ^[A-Za-z0-9_.:-]*$
   */
  admin_claim?: string | null;
  /**
   * Client ID of the registered app
   * @maxLength 255
   * @default null
   */
  client_id?: string | null;
  /**
   * Client secret (write-only, stored encrypted)
   * @maxLength 500
   * @default null
   */
  client_secret?: string | null;
  /**
   * Comma-separated, case-sensitive groups whose SSO login is refused
   * @maxLength 1000
   * @default null
   */
  denied_groups?: string | null;
  /**
   * Offer SSO login (requires issuer, client and secret)
   * @default null
   */
  enabled?: boolean | null;
  /**
   * Claim with the user's groups; empty disables group checks
   * @maxLength 100
   * @default null
   * @pattern ^[A-Za-z0-9_.:-]*$
   */
  groups_claim?: string | null;
  /**
   * Issuer URL; discovery at <issuer>/.well-known/openid-configuration
   * @maxLength 500
   * @default null
   * @pattern ^(https?://\S+)?$
   */
  issuer?: string | null;
  /**
   * Claim with the six-digit PIN (when PINs come from the provider)
   * @maxLength 100
   * @default null
   * @pattern ^[A-Za-z0-9_.:-]*$
   */
  pin_claim?: string | null;
  /**
   * Space-separated scopes; must include openid
   * @maxLength 500
   * @default null
   */
  scopes?: string | null;
}

export interface OidcTestRequest {
  /**
   * @minLength 1
   * @maxLength 500
   * @pattern ^https?://\S+$
   */
  issuer: string;
}

export interface OidcTestResponse {
  /** What was found or what went wrong */
  message: string;
  ok: boolean;
}

export interface PinAutoLockRequest {
  enabled: boolean;
}

export interface PinDashboardCategoryCount {
  /** Total repairs in this category */
  count: number;
  /** Predefined repair category name */
  name: string;
}

export interface PinDashboardRepairItem {
  /**
   * Predefined repair category name
   * @default null
   */
  category?: string | null;
  /** Repair ID */
  id: number;
}

export interface PinDashboardSummaryResponse {
  in_progress_items?: PinDashboardRepairItem[];
  in_progress_repairs: number;
  /** @default null */
  next_repair_category?: string | null;
  /** @default null */
  next_repair_id?: number | null;
  not_repaired_repairs: number;
  open_repairs: number;
  /** @default 0 */
  ready_for_pickup_count?: number;
  ready_for_pickup_items?: PinDashboardRepairItem[];
  /** @default false */
  repair_handover_enabled?: boolean;
  repaired_repairs: number;
  /** @default null */
  success_rate?: number | null;
  timeline?: RepairsTimelinePoint[];
  top_categories?: PinDashboardCategoryCount[];
  total_repairs: number;
}

export interface PinGenerateRequest {
  /** @default false */
  replace?: boolean;
}

export interface PinGeneratedResponse {
  /** @pattern ^[0-9]{6}$ */
  pin_code: string;
}

export interface PinModeChange {
  /** Must be true: all stored PINs are deleted */
  confirm_delete_pins: boolean;
  /** Mode the admin saw; the change is refused if it differs */
  current_mode: "local" | "oidc";
  /** New PIN mode */
  mode: "local" | "oidc";
}

export interface PinModeResponse {
  /** Current PIN mode */
  mode: "local" | "oidc";
  /** Whether SSO is configured (required for oidc) */
  oidc_enabled: boolean;
  /** Users with a stored PIN (deleted on a mode change) */
  pin_count: number;
}

export interface PinSessionActionResponse {
  locked: boolean;
}

export interface PinSessionStatusResponse {
  /**
   * Idle auto-lock active for this session
   * @default false
   */
  auto_lock_enabled?: boolean;
  eligible: boolean;
  /**
   * Seconds without activity until auto-lock
   * @default 60
   */
  idle_timeout_seconds?: number;
  locked: boolean;
  /** @default true */
  pin_unlock_available?: boolean;
  user?: UserResponse | null;
}

export interface PinStatusResponse {
  can_generate: boolean;
  has_pin: boolean;
  mode: "local" | "oidc";
}

export interface PinUnlockRequest {
  /** @pattern ^[0-9]{6}$ */
  pin_code: string;
}

export interface ProfileUpdate {
  /**
   * @minLength 1
   * @default null
   */
  current_password?: string | null;
  /**
   * @format email
   * @maxLength 100
   * @default null
   */
  email?: string | null;
  /**
   * @minLength 1
   * @maxLength 100
   * @default null
   */
  nachname?: string | null;
  /**
   * @minLength 8
   * @default null
   */
  password?: string | null;
  /**
   * @minLength 1
   * @maxLength 100
   * @default null
   */
  username?: string | null;
  /**
   * @minLength 1
   * @maxLength 100
   * @default null
   */
  vorname?: string | null;
}

export interface PruefgeraetResponse {
  /** Setting ID */
  id: number;
  /** Device name */
  name: string;
  /**
   * Device serial number
   * @default null
   */
  serial_number?: string | null;
}

export interface RepairAttachmentListResponse {
  /** @default [] */
  data?: RepairAttachmentResponse[];
  /** Response status (done, error) */
  reply: string;
  /** Total number of attachments */
  total: number;
}

export interface RepairAttachmentResponse {
  /** One of: log_entry, device_photo, disclaimer, cancellation, misc */
  attachment_type: string;
  content_type: string;
  id: number;
  /** @default null */
  log_id?: number | null;
  original_filename: string;
  repair_id: number;
  /** File size in bytes */
  size: number;
  stored_filename: string;
  /** @default null */
  template_version_id?: number | null;
  /** @format date-time */
  uploaded_at: string;
  uploaded_by?: UserResponse | null;
  /** @default null */
  uploaded_by_id?: number | null;
}

export interface RepairCancellationCreate {
  /**
   * Transient PNG/JPEG data URL
   * @minLength 1
   */
  signature: string;
  /**
   * Pinned cancellation version; active system version is used when omitted
   * @default null
   */
  template_version_id?: number | null;
}

export interface RepairCreate {
  /**
   * Link to existing customer
   * @default null
   */
  customer_id?: number | null;
  /**
   * Date of repair intake
   * @format date
   */
  datum: string;
  /**
   * Defect description
   * @maxLength 400
   * @default null
   */
  defekt_besch?: string | null;
  /**
   * Pinned disclaimer version; active system version is used when omitted
   * @default null
   */
  disclaimer_template_version_id?: number | null;
  /**
   * Email address
   * @format email
   * @maxLength 100
   * @default null
   */
  email?: string | null;
  /**
   * Device type
   * @minLength 1
   * @maxLength 100
   */
  geraet_art: string;
  /**
   * Last name
   * @minLength 1
   * @maxLength 100
   */
  nachname: string;
  /** FK to repair type setting */
  repair_type_id: number;
  /**
   * Phone number
   * @maxLength 40
   * @default null
   */
  telefon?: string | null;
  /**
   * Transient signature PNG/JPEG data URL
   * @maxLength 1400000
   * @default null
   */
  unterschrift?: string | null;
  /**
   * First name
   * @minLength 1
   * @maxLength 100
   */
  vorname: string;
}

export interface RepairCreateResponse {
  data?: RepairResponse | null;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Created repair ID
   * @default null
   */
  id?: number | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface RepairListItem {
  /**
   * Timestamp when the repair was closed
   * @format date-time
   * @default null
   */
  closed_at?: string | null;
  created_by?: UserResponse | null;
  /**
   * User who created the repair record
   * @default null
   */
  created_by_id?: number | null;
  customer?: CustomerResponse | null;
  /**
   * Linked customer ID
   * @default null
   */
  customer_id?: number | null;
  /**
   * Date of repair intake
   * @format date
   */
  datum: string;
  /**
   * Defect description
   * @maxLength 400
   * @default null
   */
  defekt_besch?: string | null;
  /**
   * Attachment ID of the newest device photo, if any
   * @default null
   */
  device_photo_id?: number | null;
  /**
   * DIN test performed
   * @default null
   */
  din_pruef?: boolean | null;
  /**
   * Timestamp when the device was disposed
   * @format date-time
   * @default null
   */
  disposed_at?: string | null;
  disposed_by?: UserResponse | null;
  /**
   * User who recorded the disposal
   * @default null
   */
  disposed_by_id?: number | null;
  /**
   * Device type
   * @minLength 1
   * @maxLength 100
   */
  geraet_art: string;
  /**
   * Timestamp when the device was handed back to the customer
   * @format date-time
   * @default null
   */
  handed_over_at?: string | null;
  handed_over_by?: UserResponse | null;
  /**
   * User who recorded the handover
   * @default null
   */
  handed_over_by_id?: number | null;
  /** Repair ID */
  id: number;
  latest_log?: RepairLogResponse | null;
  /**
   * QR code token
   * @maxLength 32
   */
  qr_token: string;
  repair_type?: SettingResponse | null;
  /**
   * FK to repair type setting
   * @default null
   */
  repair_type_id?: number | null;
  /**
   * Repair description
   * @maxLength 400
   * @default null
   */
  reparatur_besch?: string | null;
  /**
   * Repair duration in minutes
   * @min 0
   * @default null
   */
  reparatur_dauer?: number | null;
  /**
   * Repair status
   * @default "Offen"
   */
  status?: "Offen" | "In Bearbeitung" | "Repariert" | "Nicht Repariert";
  /**
   * Additional detail for repair status
   * @maxLength 100
   * @default null
   */
  status_detail?: string | null;
  /**
   * Liability disclaimer signed
   * @default null
   */
  unterschrift_haft?: boolean | null;
  user?: UserResponse | null;
  /**
   * Assigned reparateur (user FK)
   * @default null
   */
  user_id?: number | null;
}

export interface RepairListResponse {
  /** Number of repairs returned */
  count: number;
  data: RepairListItem[];
  /** Response status (done, error) */
  reply: string;
}

export interface RepairLogCreate {
  /**
   * Entry type: 'work' for work sessions, 'status_change' for status transitions, 'handover_change' for device handovers, or 'disposal_change' for device disposal
   * @maxLength 20
   * @default "work"
   */
  log_type?: string;
  /** Repair ID this log belongs to */
  repair_id: number;
  /**
   * Repair description
   * @maxLength 400
   * @default ""
   */
  reparatur_besch?: string;
  /**
   * Repair duration in minutes
   * @min 0
   * @default 0
   */
  reparatur_dauer?: number;
  /**
   * Status before the transition
   * @maxLength 20
   * @default null
   */
  status_from?: string | null;
  /**
   * Status after the transition
   * @maxLength 20
   * @default null
   */
  status_to?: string | null;
  /**
   * Assigned reparateur (user FK)
   * @default null
   */
  user_id?: number | null;
}

export interface RepairLogCreateResponse {
  data: RepairLogResponse;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /** Created repair log ID */
  id: number;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface RepairLogListResponse {
  data: RepairLogResponse[];
  /** Response status (done, error) */
  reply: string;
  /** Total number of repair logs */
  total: number;
}

export interface RepairLogResponse {
  /**
   * When this log entry was created
   * @format date-time
   */
  created_at: string;
  /** Repair log ID */
  id: number;
  /**
   * Entry type: 'work' for work sessions, 'status_change' for status transitions, 'handover_change' for device handovers, or 'disposal_change' for device disposal
   * @maxLength 20
   * @default "work"
   */
  log_type?: string;
  /** Repair ID this log belongs to */
  repair_id: number;
  /**
   * Repair description
   * @maxLength 400
   * @default ""
   */
  reparatur_besch?: string;
  /**
   * Repair duration in minutes
   * @min 0
   * @default 0
   */
  reparatur_dauer?: number;
  /**
   * Status before the transition
   * @maxLength 20
   * @default null
   */
  status_from?: string | null;
  /**
   * Status after the transition
   * @maxLength 20
   * @default null
   */
  status_to?: string | null;
  user?: UserResponse | null;
  /**
   * Assigned reparateur (user FK)
   * @default null
   */
  user_id?: number | null;
}

export interface RepairLogSingleResponse {
  data: RepairLogResponse;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface RepairLogUpdate {
  /**
   * @minLength 1
   * @maxLength 400
   * @default null
   */
  reparatur_besch?: string | null;
  /**
   * @min 0
   * @default null
   */
  reparatur_dauer?: number | null;
  /**
   * Assigned reparateur (user FK)
   * @default null
   */
  user_id?: number | null;
}

export interface RepairResponse {
  /**
   * Timestamp when the repair was closed
   * @format date-time
   * @default null
   */
  closed_at?: string | null;
  created_by?: UserResponse | null;
  /**
   * User who created the repair record
   * @default null
   */
  created_by_id?: number | null;
  customer?: CustomerResponse | null;
  /**
   * Linked customer ID
   * @default null
   */
  customer_id?: number | null;
  /**
   * Date of repair intake
   * @format date
   */
  datum: string;
  /**
   * Defect description
   * @maxLength 400
   * @default null
   */
  defekt_besch?: string | null;
  /**
   * DIN test performed
   * @default null
   */
  din_pruef?: boolean | null;
  /**
   * Timestamp when the device was disposed
   * @format date-time
   * @default null
   */
  disposed_at?: string | null;
  disposed_by?: UserResponse | null;
  /**
   * User who recorded the disposal
   * @default null
   */
  disposed_by_id?: number | null;
  /**
   * Device type
   * @minLength 1
   * @maxLength 100
   */
  geraet_art: string;
  /**
   * Timestamp when the device was handed back to the customer
   * @format date-time
   * @default null
   */
  handed_over_at?: string | null;
  handed_over_by?: UserResponse | null;
  /**
   * User who recorded the handover
   * @default null
   */
  handed_over_by_id?: number | null;
  /** Repair ID */
  id: number;
  /**
   * QR code token
   * @maxLength 32
   */
  qr_token: string;
  repair_type?: SettingResponse | null;
  /**
   * FK to repair type setting
   * @default null
   */
  repair_type_id?: number | null;
  /**
   * Repair description
   * @maxLength 400
   * @default null
   */
  reparatur_besch?: string | null;
  /**
   * Repair duration in minutes
   * @min 0
   * @default null
   */
  reparatur_dauer?: number | null;
  /**
   * Repair status
   * @default "Offen"
   */
  status?: "Offen" | "In Bearbeitung" | "Repariert" | "Nicht Repariert";
  /**
   * Additional detail for repair status
   * @maxLength 100
   * @default null
   */
  status_detail?: string | null;
  /**
   * Liability disclaimer signed
   * @default null
   */
  unterschrift_haft?: boolean | null;
  user?: UserResponse | null;
  /**
   * Assigned reparateur (user FK)
   * @default null
   */
  user_id?: number | null;
}

export interface RepairSingleResponse {
  data: RepairResponse;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface RepairUpdate {
  /**
   * Date of repair intake
   * @format date
   * @default null
   */
  datum?: string | null;
  /**
   * Defect description
   * @maxLength 400
   * @default null
   */
  defekt_besch?: string | null;
  /**
   * DIN test performed
   * @default null
   */
  din_pruef?: boolean | null;
  /**
   * Device type
   * @minLength 1
   * @maxLength 100
   * @default null
   */
  geraet_art?: string | null;
  /**
   * FK to repair type setting
   * @default null
   */
  repair_type_id?: number | null;
  /**
   * Repair description
   * @maxLength 400
   * @default null
   */
  reparatur_besch?: string | null;
  /**
   * Repair duration in minutes
   * @min 0
   * @default null
   */
  reparatur_dauer?: number | null;
  /**
   * Repair status
   * @default null
   */
  status?: "Offen" | "In Bearbeitung" | "Repariert" | "Nicht Repariert" | null;
  /**
   * Additional detail for repair status
   * @maxLength 100
   * @default null
   */
  status_detail?: string | null;
  /**
   * Liability disclaimer signed
   * @default null
   */
  unterschrift_haft?: boolean | null;
  /**
   * Assigned reparateur (user FK)
   * @default null
   */
  user_id?: number | null;
}

export interface RepairsTimelinePoint {
  /**
   * Repairs with status 'Repariert'
   * @default 0
   */
  abgeschlossen?: number;
  /**
   * Repairs with status 'In Bearbeitung'
   * @default 0
   */
  in_bearbeitung?: number;
  /** Human-readable label, e.g. 'KW 20 2026' */
  label: string;
  /**
   * Repairs with status 'Nicht Repariert'
   * @default 0
   */
  nicht_repariert?: number;
  /**
   * Repairs with status 'Offen'
   * @default 0
   */
  offen?: number;
  /** ISO year-week, e.g. '2026-20' */
  week: string;
}

export interface RepairsTimelineResponse {
  /** @default [] */
  data?: RepairsTimelinePoint[];
}

export interface SecuritySettings {
  /**
   * Failed password logins per client IP within the window
   * @min 3
   * @max 200
   * @default 10
   */
  login_max_failed_per_ip?: number;
  /**
   * Failed password logins per username within the window
   * @min 3
   * @max 50
   * @default 5
   */
  login_max_failed_per_user?: number;
  /**
   * Window for the password login limits (minutes)
   * @min 1
   * @max 1440
   * @default 15
   */
  login_rate_window_minutes?: number;
  /**
   * Inactivity before a session with auto-lock switched on is locked (seconds)
   * @min 15
   * @max 3600
   * @default 60
   */
  pin_idle_timeout_seconds?: number;
  /**
   * Wrong PINs across all sessions within the window before PIN unlock pauses
   * @min 5
   * @max 200
   * @default 15
   */
  pin_max_failed_global?: number;
  /**
   * Wrong PINs per primary login account within the window
   * @min 3
   * @max 50
   * @default 5
   */
  pin_max_failed_per_account?: number;
  /**
   * Wrong PINs per browser session before it is logged out
   * @min 3
   * @max 20
   * @default 5
   */
  pin_max_failed_per_session?: number;
  /**
   * Window for the account and global PIN limits (minutes)
   * @min 1
   * @max 1440
   * @default 15
   */
  pin_rate_window_minutes?: number;
}

export interface SecuritySettingsUpdate {
  /**
   * Failed password logins per client IP within the window
   * @min 3
   * @max 200
   * @default null
   */
  login_max_failed_per_ip?: number | null;
  /**
   * Failed password logins per username within the window
   * @min 3
   * @max 50
   * @default null
   */
  login_max_failed_per_user?: number | null;
  /**
   * Window for the password login limits (minutes)
   * @min 1
   * @max 1440
   * @default null
   */
  login_rate_window_minutes?: number | null;
  /**
   * Inactivity before a session with auto-lock switched on is locked (seconds)
   * @min 15
   * @max 3600
   * @default null
   */
  pin_idle_timeout_seconds?: number | null;
  /**
   * Wrong PINs across all sessions within the window before PIN unlock pauses
   * @min 5
   * @max 200
   * @default null
   */
  pin_max_failed_global?: number | null;
  /**
   * Wrong PINs per primary login account within the window
   * @min 3
   * @max 50
   * @default null
   */
  pin_max_failed_per_account?: number | null;
  /**
   * Wrong PINs per browser session before it is logged out
   * @min 3
   * @max 20
   * @default null
   */
  pin_max_failed_per_session?: number | null;
  /**
   * Window for the account and global PIN limits (minutes)
   * @min 1
   * @max 1440
   * @default null
   */
  pin_rate_window_minutes?: number | null;
}

export interface SettingCreate {
  /** Dropdown the value belongs to */
  category: "repair_type" | "test_device";
  /**
   * @minLength 1
   * @maxLength 200
   */
  name: string;
  /**
   * @maxLength 100
   * @default null
   */
  serial_number?: string | null;
  /** @default 0 */
  sort_order?: number;
}

export interface SettingOption {
  id: number;
  name: string;
  /**
   * Only set for testing devices
   * @default null
   */
  serial_number?: string | null;
}

export interface SettingResponse {
  category: string;
  /** @format date-time */
  created_at: string;
  id: number;
  is_active: boolean;
  name: string;
  /** @default null */
  serial_number?: string | null;
  sort_order: number;
  /** @format date-time */
  updated_at: string;
}

export interface SettingSingleResponse {
  data: SettingResponse;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface SettingUpdate {
  /** @default null */
  is_active?: boolean | null;
  /**
   * @minLength 1
   * @maxLength 200
   * @default null
   */
  name?: string | null;
  /** @default null */
  serial_number?: string | null;
  /** @default null */
  sort_order?: number | null;
}

export type SettingsGroupedResponse = Record<string, SettingOption[]>;

export interface UploadSettings {
  /**
   * Largest single repair attachment (photo, video, PDF)
   * @min 1
   * @max 100
   * @default 20
   */
  attachment_max_mb?: number;
  /**
   * Largest celebration sound (MP3)
   * @min 1
   * @max 20
   * @default 2
   */
  celebration_sound_max_mb?: number;
  /**
   * Largest upload request (all files of one upload)
   * @min 1
   * @max 100
   * @default 25
   */
  request_max_mb?: number;
}

export interface UploadSettingsUpdate {
  /**
   * Largest single repair attachment (photo, video, PDF)
   * @min 1
   * @max 100
   * @default null
   */
  attachment_max_mb?: number | null;
  /**
   * Largest celebration sound (MP3)
   * @min 1
   * @max 20
   * @default null
   */
  celebration_sound_max_mb?: number | null;
  /**
   * Largest upload request (all files of one upload)
   * @min 1
   * @max 100
   * @default null
   */
  request_max_mb?: number | null;
}

export interface UserCreate {
  /**
   * @format email
   * @maxLength 100
   */
  email: string;
  /** @default true */
  is_active?: boolean;
  /** @default false */
  is_admin?: boolean;
  /**
   * @minLength 1
   * @maxLength 100
   */
  nachname: string;
  /** @minLength 8 */
  password: string;
  /**
   * @minLength 1
   * @maxLength 100
   */
  username: string;
  /**
   * @minLength 1
   * @maxLength 100
   */
  vorname: string;
}

export interface UserListResponse {
  count: number;
  data: UserResponse[];
  /** Response status (done, error) */
  reply: string;
}

export interface UserResponse {
  /** @default null */
  avatar_url?: string | null;
  /** @format date-time */
  created_at: string;
  email: string;
  id: number;
  is_active: boolean;
  is_admin: boolean;
  /** @default null */
  nachname?: string | null;
  username: string;
  /** @default null */
  vorname?: string | null;
}

export interface UserSingleResponse {
  data: UserResponse;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface UserUpdate {
  /**
   * @format email
   * @maxLength 100
   * @default null
   */
  email?: string | null;
  /** @default null */
  is_active?: boolean | null;
  /** @default null */
  is_admin?: boolean | null;
  /**
   * @minLength 1
   * @maxLength 100
   * @default null
   */
  nachname?: string | null;
  /**
   * @minLength 8
   * @default null
   */
  password?: string | null;
  /**
   * @minLength 1
   * @maxLength 100
   * @default null
   */
  username?: string | null;
  /**
   * @minLength 1
   * @maxLength 100
   * @default null
   */
  vorname?: string | null;
}

export interface VdeTestCreate {
  /**
   * Leakage current test: True=passed, False=failed
   * @default null
   */
  ableitstrom_pruefung?: boolean | null;
  /**
   * Comments/Defects
   * @default null
   */
  bemerkungen?: string | null;
  /**
   * When this test was performed (defaults to now)
   * @format date-time
   * @default null
   */
  created_at?: string | null;
  /**
   * Electrician supervising EuP test
   * @maxLength 100
   * @default null
   */
  electrician?: string | null;
  /** Overall result: True=passed, False=failed */
  gesamtergebnis: boolean;
  /**
   * Insulation test: True=passed, False=failed
   * @default null
   */
  isolationspruefung?: boolean | null;
  /**
   * Testing device name
   * @maxLength 100
   * @default null
   */
  pruefgeraet_name?: string | null;
  /**
   * Testing device serial number
   * @maxLength 100
   * @default null
   */
  pruefgeraet_serial?: string | null;
  /**
   * Tester name (legacy text, derived from prufer_user_id)
   * @maxLength 100
   * @default null
   */
  prufer?: string | null;
  /**
   * FK to users table — who performed the test
   * @default null
   */
  prufer_user_id?: number | null;
  /** Repair ID this test belongs to */
  repair_id: number;
  /**
   * Protection class
   * @default null
   */
  schutzklasse?: string | null;
  /**
   * Protective conductor test: True=passed, False=failed
   * @default null
   */
  schutzleiter_pruefung?: boolean | null;
  /**
   * Housing inspection: True=passed, False=failed
   * @default null
   */
  sichtpruefung_gehaeuse?: boolean | null;
  /**
   * Cable inspection: True=passed, False=failed
   * @default null
   */
  sichtpruefung_kabel?: boolean | null;
  /**
   * Safety devices inspection: True=passed, False=failed
   * @default null
   */
  sichtpruefung_sicherheit?: boolean | null;
  /**
   * Plug inspection: True=passed, False=failed
   * @default null
   */
  sichtpruefung_stecker?: boolean | null;
  /**
   * Strain relief inspection: True=passed, False=failed
   * @default null
   */
  sichtpruefung_zugentlastung?: boolean | null;
}

export interface VdeTestCreateResponse {
  data?: VdeTestResponse | null;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Created VDE test ID
   * @default null
   */
  id?: number | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface VdeTestListResponse {
  data: VdeTestResponse[];
  /** Response status (done, error) */
  reply: string;
  /** Total number of VDE tests */
  total: number;
}

export interface VdeTestResponse {
  /**
   * Leakage current test: True=passed, False=failed
   * @default null
   */
  ableitstrom_pruefung?: boolean | null;
  /**
   * Comments/Defects
   * @default null
   */
  bemerkungen?: string | null;
  /**
   * When this test was performed
   * @format date-time
   */
  created_at: string;
  /**
   * Electrician supervising EuP test
   * @maxLength 100
   * @default null
   */
  electrician?: string | null;
  /** Overall result: True=passed, False=failed */
  gesamtergebnis: boolean;
  /** VDE test ID */
  id: number;
  /**
   * Insulation test: True=passed, False=failed
   * @default null
   */
  isolationspruefung?: boolean | null;
  /**
   * Testing device name
   * @maxLength 100
   * @default null
   */
  pruefgeraet_name?: string | null;
  /**
   * Testing device serial number
   * @maxLength 100
   * @default null
   */
  pruefgeraet_serial?: string | null;
  /**
   * Tester name (legacy text, derived from prufer_user_id)
   * @maxLength 100
   * @default null
   */
  prufer?: string | null;
  prufer_user?: UserResponse | null;
  /**
   * FK to users table — who performed the test
   * @default null
   */
  prufer_user_id?: number | null;
  /** Repair ID this test belongs to */
  repair_id: number;
  /**
   * Protection class
   * @default null
   */
  schutzklasse?: string | null;
  /**
   * Protective conductor test: True=passed, False=failed
   * @default null
   */
  schutzleiter_pruefung?: boolean | null;
  /**
   * Housing inspection: True=passed, False=failed
   * @default null
   */
  sichtpruefung_gehaeuse?: boolean | null;
  /**
   * Cable inspection: True=passed, False=failed
   * @default null
   */
  sichtpruefung_kabel?: boolean | null;
  /**
   * Safety devices inspection: True=passed, False=failed
   * @default null
   */
  sichtpruefung_sicherheit?: boolean | null;
  /**
   * Plug inspection: True=passed, False=failed
   * @default null
   */
  sichtpruefung_stecker?: boolean | null;
  /**
   * Strain relief inspection: True=passed, False=failed
   * @default null
   */
  sichtpruefung_zugentlastung?: boolean | null;
}

export interface VdeTestSingleResponse {
  data: VdeTestResponse;
  /**
   * Error message if reply is error
   * @default null
   */
  error?: string | null;
  /**
   * Response message
   * @default null
   */
  message?: string | null;
  /** Response status (done, error) */
  reply: string;
}

export interface WorkshopNetworkResponse {
  /**
   * Requests through Cloudflare (tunnel / Access) count as outside the workshop
   * @default true
   */
  cloudflare_is_external?: boolean;
  /** Client IP of this request as the backend sees it */
  current_ip: string;
  /** Whether this request counts as coming from the workshop */
  current_is_workshop: boolean;
  /**
   * Comma-separated IP ranges of the workshop (CIDR, e.g. 192.168.178.0/24); empty: every address counts as workshop
   * @maxLength 2000
   * @default ""
   */
  workshop_networks?: string;
}

export interface WorkshopNetworkSettingsUpdate {
  /**
   * Requests through Cloudflare (tunnel / Access) count as outside the workshop
   * @default null
   */
  cloudflare_is_external?: boolean | null;
  /**
   * Comma-separated IP ranges of the workshop (CIDR, e.g. 192.168.178.0/24); empty: every address counts as workshop
   * @maxLength 2000
   * @default null
   */
  workshop_networks?: string | null;
}

export interface UploadMyAvatarPayload {
  /**
   * PNG, JPEG, or WebP image (max. 5 MB)
   * @format binary
   */
  file: File;
}

export interface OidcLoginParams {
  /** Relative path to return to after login */
  next?: string;
}

export interface UploadCelebrationSoundPayload {
  /**
   * MP3 file (max. 2 MB)
   * @format binary
   */
  file: File;
}

export interface UploadLogoPayload {
  /**
   * PNG or JPEG image file
   * @format binary
   */
  file: File;
}

export interface SearchCustomersParams {
  /** Search text (name, phone or email) */
  q?: string;
}

export interface DeleteCustomerParams {
  /** Customer ID */
  customerId: number;
}

export interface GetCustomerParams {
  /** Customer ID */
  customerId: number;
}

export interface UpdateCustomerParams {
  /** Customer ID */
  customerId: number;
}

export interface GetActiveDocumentTemplateParams {
  role: "disclaimer" | "cancellation";
}

export interface GetDocumentTemplateParams {
  templateId: number;
}

export interface UpdateDocumentTemplateParams {
  templateId: number;
}

export interface PreviewDocumentTemplateParams {
  templateId: number;
}

export interface RenderDocumentTemplateParams {
  templateId: number;
}

export interface CreateDocumentTemplateVersionParams {
  templateId: number;
}

export interface PublishDocumentTemplateVersionParams {
  templateId: number;
  versionId: number;
}

export interface ListRepairsParams {
  /** Filter repairs by customer ID */
  customer_id?: number;
  /** Only repairs the workshop still deals with: Offen, In Bearbeitung and, with handover tracking enabled, closed repairs awaiting pickup */
  active?: boolean;
  /** Filter repairs by assigned user ID */
  user_id?: number;
}

export interface GetRepairByQrTokenParams {
  /** QR token of the repair */
  token: string;
}

export interface DeleteRepairParams {
  /** Repair ID */
  id: number;
}

export interface UpdateRepairParams {
  /** ID of the repair to update */
  id: number;
}

export interface GetRepairCancellationParams {
  /** Repair ID */
  id: number;
}

export interface CreateOrUploadRepairCancellationParams {
  /** Repair ID */
  id: number;
}

export interface GetRepairDisclaimerParams {
  /** Repair ID */
  id: number;
}

export interface UploadRepairDisclaimerPayload {
  /** Signed disclaimer PDF */
  file: File;
}

export interface UploadRepairDisclaimerParams {
  /** Repair ID */
  id: number;
}

export interface ResetRepairDisposalParams {
  id: number;
}

export interface RecordRepairDisposalParams {
  id: number;
}

export interface ResetRepairHandoverParams {
  id: number;
}

export interface RecordRepairHandoverParams {
  id: number;
}

export type PrintRepairLabelPayload = object;

export interface PrintRepairLabelParams {
  /** ID of the repair to print a label for */
  id: number;
}

export interface ListRepairAttachmentsParams {
  attachment_type?:
    | "log_entry"
    | "device_photo"
    | "disclaimer"
    | "cancellation"
    | "misc";
  log_id?: number;
  repairId: number;
}

export interface UploadRepairAttachmentsPayload {
  /** One or more files to upload */
  files: File[];
  /** Attachment type: log_entry, device_photo, disclaimer, cancellation, misc (default: misc). device_photo takes exactly one image and replaces the previous device photo. */
  attachment_type?: string;
  /** Link to a repair log entry */
  log_id?: number;
  /** User ID of the uploader */
  uploaded_by_id?: number;
}

export interface UploadRepairAttachmentsParams {
  repairId: number;
}

export interface DeleteRepairAttachmentParams {
  repairId: number;
  attachmentId: number;
}

export interface GetRepairAttachmentParams {
  repairId: number;
  attachmentId: number;
}

export interface ListRepairLogsParams {
  /** The repair ID */
  repairId: number;
}

export interface CreateRepairLogParams {
  /** The repair ID */
  repairId: number;
}

export interface DeleteRepairLogParams {
  repairId: number;
  logId: number;
}

export interface GetRepairLogParams {
  /** The repair ID */
  repairId: number;
  /** The repair log ID */
  logId: number;
}

export interface UpdateRepairLogParams {
  /** Repair ID */
  repairId: number;
  /** Repair log ID */
  logId: number;
}

export interface ListVdeTestsParams {
  /** The repair ID */
  repairId: number;
}

export interface CreateVdeTestParams {
  /** The repair ID */
  repairId: number;
}

export interface GetVdeTestParams {
  /** The repair ID */
  repairId: number;
  /** The VDE test ID */
  testId: number;
}

export interface GetVdeTestPdfParams {
  repairId: number;
  testId: number;
}

export interface PrintBlankDocumentTemplateParams {
  templateId: number;
}

export interface DeleteSettingParams {
  settingId: number;
}

export interface UpdateSettingParams {
  settingId: number;
}

export interface DeactivateUserParams {
  /** User ID */
  userId: number;
}

export interface GetUserParams {
  /** User ID */
  userId: number;
}

export interface UpdateUserParams {
  /** User ID */
  userId: number;
}

export interface GetUserAvatarParams {
  /** User ID */
  userId: number;
}
