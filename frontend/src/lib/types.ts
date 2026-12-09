/**
 * Shared API shapes. These mirror the DRF serializers in the backend. Keep them in sync when
 * the backend contract changes.
 */

export type Page<T> = { count?: number; next?: string | null; previous?: string | null; results: T[] };

/** DRF list endpoints are paginated by default. Some endpoints return a bare array. */
export function unwrapList<T>(data: Page<T> | T[]): T[] {
  return Array.isArray(data) ? data : data.results;
}

export type UserRef = { id: string; email: string; full_name: string; phone?: string };

export type PropertyData = {
  id: string;
  property_type: string;
  country: string;
  city: string;
  district: string;
  address: string;
  latitude: string | null;
  longitude: string | null;
  rooms: number;
  total_area: string;
  living_area: string | null;
  kitchen_area: string | null;
  floor: number;
  total_floors: number;
  building_year: number | null;
  building_type: string;
  condition: string;
};

export type ListingDetail = {
  id: string;
  property: PropertyData;
  publisher_type: string;
  contact_person: string;
  contact_phone: string;
  price: string;
  currency: string;
  description: string;
  status: string;
  verification_status: string;
  moderation_status: string;
  moderation_comment: string;
  published_at: string | null;
  expires_at: string | null;
  photos: { id: string; url: string }[];
  is_owner: boolean;
};

export type ListingSummary = {
  id: string;
  property: PropertyData;
  price: string;
  currency: string;
  status: string;
  verification_status: string;
  publisher_type: string;
  published_at: string | null;
  cover_photo: string | null;
};

export type DealRequest = {
  id: string;
  listing_id: string;
  listing: ListingDetail;
  buyer: UserRef;
  proposed_price: string;
  message: string;
  status: string;
  expires_at: string | null;
  responded_at: string | null;
  deal: string | null;
  created_at: string;
};

export type Terms = {
  id: string;
  version_number: number;
  status: string;
  price: string;
  currency: string;
  payment_method: string;
  payment_conditions: string;
  deposit_conditions: string;
  mortgage_details: string;
  handover_date: string | null;
  vacating_date: string | null;
  included_items: string;
  additional_conditions: string;
  created_at: string;
};

export type Deal = {
  id: string;
  listing_id: string;
  status: string;
  is_terminal: boolean;
  deposit_due_at: string | null;
  deposit_confirmed_at: string | null;
  cancel_fault: string;
  buyer: UserRef;
  seller: UserRef;
  current_terms: Terms | null;
  participants: { id: string; role: string; user: UserRef }[];
  cancel_reason: string;
  dispute_reason: string;
  completed_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
};

export type DealTask = {
  id: string;
  stage: string;
  title: string;
  mandatory: boolean;
  status: string;
  assigned_to: string | null;
  due_date: string | null;
  completed_at: string | null;
  completed_by: string | null;
  created_at: string;
};

export type DealActivity = {
  id: string;
  action: string;
  payload: Record<string, unknown>;
  actor: UserRef | null;
  created_at: string;
};

export type DealComment = {
  id: string;
  body: string;
  author: UserRef;
  task: string | null;
  terms: string | null;
  document: string | null;
  created_at: string;
};

export type DocumentVersion = {
  id: string;
  version_number: number;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  created_at: string;
};

export type DealPayment = {
  id: string;
  kind: "DEPOSIT" | "FULL_PAYMENT" | "DEPOSIT_RETURN" | "PLATFORM_FEE";
  status: "OBLIGATION" | "CLAIMED" | "CONFIRMED" | "CANCELLED";
  amount: string;
  payer: UserRef;
  payee: UserRef | null;
  receipt_document_id: string | null;
  receipt_title: string | null;
  claimed_at: string | null;
  confirmed_at: string | null;
  created_at: string;
};

export type DealDocument = {
  id: string;
  category: string;
  title: string;
  review_status: string;
  review_comment: string;
  reviewed_at: string | null;
  uploaded_by: string | null;
  latest_version: DocumentVersion | null;
  versions: DocumentVersion[];
  approvals: DocumentApprovalRow[];
  created_at: string;
};

/** One participant's row on the approval board of the latest document version. */
export type DocumentApprovalRow = {
  user_id: string;
  full_name: string;
  role: "BUYER" | "SELLER" | "PROFESSIONAL" | "OTHER";
  required: boolean;
  decision: "APPROVED" | "NEEDS_CHANGES" | null;
  comment: string;
  decided_at: string | null;
};

export type CompletionStatus = {
  /** Machine codes such as "mandatory_tasks_open". Shown to users via ru.ts. */
  blockers: string[];
  /** Stage code to whether every mandatory task in that stage is done. */
  stages: Record<string, boolean>;
};

export type PublicProfessional = {
  id: string;
  category: string;
  display_name: string;
  specializations: string;
  description: string;
  experience_years: number | null;
  city: string;
  status: string;
  contact_phone: string;
  contact_email: string;
};

export type Assignment = {
  id: string;
  deal_id: string;
  professional: PublicProfessional;
  status: string;
  buyer_approved_at: string | null;
  seller_approved_at: string | null;
  activated_at: string | null;
  revoked_at: string | null;
  created_at: string;
};

export type Invitation = {
  id: string;
  deal_id: string;
  professional: PublicProfessional;
  status: string;
  message: string;
  created_at: string;
  responded_at: string | null;
};

export type QualificationDocument = { id: string; filename: string; uploaded_at: string };

export type OwnProfessionalProfile = PublicProfessional & {
  status_reason: string;
  qualification_documents: QualificationDocument[];
};

export type ProfessionalApplication = PublicProfessional & {
  user_email: string;
  user_name: string;
  documents: QualificationDocument[];
};

export type ListingHistoryEntry = {
  action: string;
  actor_name: string;
  created_at: string;
  changes: Record<string, { old: string; new: string }>;
  filename: string;
  comment: string;
};
