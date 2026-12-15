import { reactive } from "vue"
import { api } from "./api"

const M = "centhr.api.notifications"
const LOG = "frappe.desk.doctype.notification_log.notification_log"
const POLL_MS = 60_000

export interface NotificationRow {
	name: string
	type: string
	subject: string
	document_type: string | null
	document_name: string | null
	from_user: string | null
	from_user_name: string | null
	read: 0 | 1
	creation: string
	outcome: "approved" | "rejected" | null
	link: string | null
}

export interface PendingApproval {
	name: string
	doctype: string
	docname: string
	workflow_state: string
	title: string
	creation: string
	transitions: string[]
	/** Set when the approval is taken on another page (IOU dashboard). */
	link: string | null
}

/** Unread notifications and pending approvals, for the sidebar badge. */
export const summary = reactive({ unread: 0, pending: 0 })

export async function refreshSummary() {
	const res = await api<{ unread: number; pending: number }>(`${M}.get_notification_summary`, {}, { silent: true }).catch(
		() => null
	)
	if (res) Object.assign(summary, res)
}

let timer: number | undefined

/** Keeps the badge current while the app is open. */
export function startSummaryPolling() {
	if (timer) return
	refreshSummary()
	timer = window.setInterval(() => document.visibilityState === "visible" && refreshSummary(), POLL_MS)
}

export function getNotifications(args: { doctype?: string; unread_only?: number; start?: number; limit?: number }) {
	return api<{ rows: NotificationRow[]; total: number }>(`${M}.get_notifications`, args)
}

export function getNotificationDoctypes() {
	return api<string[]>(`${M}.get_notification_doctypes`)
}

export function getPendingApprovals(doctype?: string) {
	return api<PendingApproval[]>(`${M}.get_pending_approvals`, { doctype })
}

export async function applyPendingAction(doctype: string, name: string, action: string) {
	const res = await api(`${M}.apply_pending_action`, { doctype, name, action })
	refreshSummary()
	return res
}

export async function markAsRead(name: string) {
	await api(`${LOG}.mark_as_read`, { docname: name }, { silent: true }).catch(() => null)
	refreshSummary()
}

export async function markAllAsRead() {
	await api(`${LOG}.mark_all_as_read`)
	refreshSummary()
}
