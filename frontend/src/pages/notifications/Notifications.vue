<template>
	<PageHeader :crumbs="[{ label: 'Notifications' }]">
		<template #actions>
			<Button
				v-if="tab !== 'pending' && summary.unread"
				icon-left="lucide-check-check"
				label="Mark all as read"
				:loading="markingAll"
				@click="onMarkAll"
			/>
		</template>
	</PageHeader>

	<div class="flex-1 overflow-y-auto">
		<div class="mx-auto flex max-w-[960px] flex-col gap-4 p-4 sm:p-5">
			<div class="flex flex-wrap items-center gap-2">
				<SegmentedTabs v-model="tab" :tabs="tabs" />
				<div class="ml-auto">
					<FilterSelect v-model="doctype" :options="doctypes" placeholder="Doctype" />
				</div>
			</div>

			<!-- Pending approvals -->
			<section v-if="tab === 'pending'" class="rounded-5 border border-ch-line bg-ch-surface">
				<div
					v-for="p in pending"
					:key="p.name"
					class="flex flex-wrap items-center gap-3 border-b border-ch-line px-4 py-3 last:border-0"
				>
					<span class="flex size-8 shrink-0 items-center justify-center rounded-full bg-ch-amber-bg text-ch-amber-ink">
						<span class="lucide-hourglass size-4" />
					</span>
					<RouterLink :to="linkFor(p.doctype, p.docname, p.link)" class="min-w-0 flex-1 hover:underline">
						<div class="truncate text-[13.5px] font-medium text-ch-ink">{{ p.title || p.docname }}</div>
						<div class="mt-0.5 flex flex-wrap items-center gap-1.5 text-[12.5px] text-ch-ink-3">
							<DoctypeBadge :doctype="p.doctype" />
							<span>{{ p.docname }}</span>
							<span>·</span>
							<span>{{ timeAgo(p.creation) }}</span>
						</div>
					</RouterLink>
					<StatusBadge doctype="workflow" :status="p.workflow_state" />
					<div class="flex gap-2">
						<Button v-if="p.link" label="Open in IOU" icon-right="lucide-arrow-right" :route="p.link" />
						<Button
							v-for="action in p.link ? [] : p.transitions"
							:key="action"
							:variant="isPositiveAction(action) ? 'solid' : 'subtle'"
							:theme="isNegativeAction(action) ? 'red' : 'gray'"
							:label="action"
							:loading="acting === `${p.name}:${action}`"
							:disabled="!!acting && acting !== `${p.name}:${action}`"
							@click="onAction(p, action)"
						/>
					</div>
				</div>
				<p v-if="!loading && !pending.length" class="py-10 text-center text-[13px] text-ch-ink-3">
					Nothing waiting for a decision.
				</p>
			</section>

			<!-- Notification log -->
			<section v-else class="rounded-5 border border-ch-line bg-ch-surface">
				<button
					v-for="n in rows"
					:key="n.name"
					class="flex w-full items-start gap-3 border-b border-ch-line px-4 py-3 text-left last:border-0 hover:bg-ch-hover"
					@click="onOpen(n)"
				>
					<span class="flex size-8 shrink-0 items-center justify-center rounded-full" :class="TONE_CLASS[toneOf(n)]">
						<span class="size-4" :class="iconOf(n)" />
					</span>
					<div class="min-w-0 flex-1">
						<div class="text-[13.5px] text-ch-ink" :class="{ 'font-medium': !n.read }">{{ n.subject }}</div>
						<div class="mt-0.5 flex flex-wrap items-center gap-1.5 text-[12.5px] text-ch-ink-3">
							<DoctypeBadge v-if="n.document_type" :doctype="n.document_type" />
							<span v-if="n.from_user_name">{{ n.from_user_name }}</span>
							<span v-if="n.from_user_name">·</span>
							<span>{{ timeAgo(n.creation) }}</span>
						</div>
					</div>
					<span v-if="!n.read" class="mt-2 size-2 shrink-0 rounded-full bg-ch-blue-dot" aria-label="Unread" />
				</button>
				<p v-if="!loading && !rows.length" class="py-10 text-center text-[13px] text-ch-ink-3">
					{{ tab === "unread" ? "You're all caught up." : "No notifications yet." }}
				</p>
				<div v-if="rows.length < total" class="flex justify-center border-t border-ch-line p-3">
					<Button label="Load more" :loading="loading" @click="loadRows(true)" />
				</div>
			</section>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed, defineComponent, h, onMounted, ref, watch } from "vue"
import { useRouter } from "vue-router"
import { Button } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import FilterSelect from "@/components/FilterSelect.vue"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import {
	applyPendingAction,
	getNotificationDoctypes,
	getNotifications,
	getPendingApprovals,
	markAllAsRead,
	markAsRead,
	summary,
	type NotificationRow,
	type PendingApproval,
} from "@/data/notifications"
import { isNegativeAction, isPositiveAction } from "@/data/workflow"
import { timeAgo } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import type { Tone } from "@/utils/status"

const PAGE = 20
const APP_BASE = "/centhr/"
const IOU_DOCTYPES = ["Employee Advance", "Expense Claim", "IOU and Loans"]
const TONE_CLASS: Record<Tone, string> = {
	green: "bg-ch-green-bg text-ch-green-ink",
	red: "bg-ch-red-bg text-ch-red-ink",
	amber: "bg-ch-amber-bg text-ch-amber-ink",
	blue: "bg-ch-blue-bg text-ch-blue-ink",
	gray: "bg-ch-gray-bg text-ch-gray-ink",
}

/** The source DocType of a notification, as a small tag. */
const DoctypeBadge = defineComponent({
	props: { doctype: { type: String, required: true } },
	setup: (props) => () =>
		h("span", { class: "rounded-3 bg-ch-subtle px-1.5 py-px text-[11.5px] font-medium text-ch-ink-2" }, props.doctype),
})

const router = useRouter()
const tab = ref<"all" | "unread" | "pending">("all")
const doctype = ref("")
const doctypes = ref<string[]>([])
const rows = ref<NotificationRow[]>([])
const total = ref(0)
const pending = ref<PendingApproval[]>([])
const loading = ref(false)
const acting = ref<string | null>(null)
const markingAll = ref(false)

const tabs = computed(() => [
	{ label: "All", value: "all" },
	{ label: "Unread", value: "unread", count: summary.unread },
	{ label: "Pending approvals", value: "pending", count: summary.pending },
])

function linkFor(dt: string | null, name: string | null, link?: string | null) {
	if (link) return link
	if (dt && IOU_DOCTYPES.includes(dt)) return "/iou/dashboard"
	return routeFor(dt || undefined, name) || "/notifications"
}

/** The CentHR page a notification names itself; other apps' links point at Desk. */
function pageOf(link: string | null) {
	return link?.startsWith(APP_BASE) ? link.slice(APP_BASE.length - 1) : null
}

function toneOf(n: NotificationRow): Tone {
	if (n.outcome === "approved") return "green"
	if (n.outcome === "rejected") return "red"
	return n.type === "Alert" ? "amber" : "blue"
}

function iconOf(n: NotificationRow) {
	if (n.outcome === "approved") return "lucide-circle-check"
	if (n.outcome === "rejected") return "lucide-circle-x"
	const icons: Record<string, string> = {
		Mention: "lucide-at-sign",
		Assignment: "lucide-user-plus",
		Share: "lucide-share-2",
		"Energy Point": "lucide-zap",
	}
	return icons[n.type] || "lucide-bell"
}

async function loadRows(more = false) {
	loading.value = true
	try {
		const res = await getNotifications({
			doctype: doctype.value || undefined,
			unread_only: tab.value === "unread" ? 1 : 0,
			start: more ? rows.value.length : 0,
			limit: PAGE,
		})
		rows.value = more ? [...rows.value, ...res.rows] : res.rows
		total.value = res.total
	} finally {
		loading.value = false
	}
}

async function loadPending() {
	loading.value = true
	try {
		pending.value = await getPendingApprovals(doctype.value || undefined)
	} finally {
		loading.value = false
	}
}

function load() {
	return tab.value === "pending" ? loadPending() : loadRows()
}

async function onOpen(n: NotificationRow) {
	if (!n.read) {
		n.read = 1
		markAsRead(n.name)
	}
	const to = linkFor(n.document_type, n.document_name, pageOf(n.link))
	if (to !== "/notifications") router.push(to)
}

async function onAction(p: PendingApproval, action: string) {
	acting.value = `${p.name}:${action}`
	try {
		await applyPendingAction(p.doctype, p.docname, action)
		await loadPending()
	} catch {
		// Shown by the api helper
	} finally {
		acting.value = null
	}
}

async function onMarkAll() {
	markingAll.value = true
	try {
		await markAllAsRead()
		await loadRows()
	} finally {
		markingAll.value = false
	}
}

watch([tab, doctype], load)
onMounted(() => {
	load()
	getNotificationDoctypes()
		.then((d) => (doctypes.value = d))
		.catch(() => null)
})
</script>
