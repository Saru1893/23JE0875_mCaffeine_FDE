export type Role = 'CREATOR' | 'APPROVER'
export type POStatus = 'DRAFT' | 'SUBMITTED' | 'APPROVED' | 'REJECTED'

export interface User {
  id: number
  username: string
  email: string
  roles: Role[]
}

export interface LineItem {
  id?: number
  sku: string
  description: string
  quantity: string
  unit_price: string
  line_total: string
}

export interface ValidationIssue {
  field: string
  message: string
  severity: 'error' | 'warning'
}

export interface PurchaseOrder {
  id: number
  po_number: string
  po_date: string
  vendor_name: string
  vendor_address: string | null
  document_total: string
  calculated_total: string | null
  totals_match: boolean | null
  status: POStatus
  creator_id: number
  creator_username: string | null
  pdf_storage_path: string | null
  extraction_method: string | null
  line_items: LineItem[]
  validation: ValidationIssue[]
  created_at: string
  updated_at: string
}

export interface HistoryEntry {
  id: number
  purchase_order_id: number
  user_id: number
  username: string | null
  action: string
  previous_status: string | null
  new_status: string
  remark: string | null
  created_at: string
}

export interface ExtractedLineItem {
  sku: string
  description: string
  quantity: string
  unit_price: string
  line_total: string
}

export interface ExtractedPO {
  po_number: string | null
  po_date: string | null
  vendor_name: string | null
  vendor_address: string | null
  document_total: string | null
  line_items: ExtractedLineItem[]
}

export interface UploadResult {
  readable: boolean
  message: string | null
  extraction_method: string
  pdf_storage_path: string
  extracted: ExtractedPO
}
