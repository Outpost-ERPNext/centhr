<template>
	<div class="flex flex-col gap-6">
		<div class="flex flex-wrap items-center justify-between gap-3">
			<p class="text-[13px] text-ch-ink-3">
				<template v-if="data">{{ formatDate(data.period_range.from_date) }} – {{ formatDate(data.period_range.to_date) }}</template>
			</p>
			<Select v-model="period" class="w-48" :options="PERIODS.map((p) => ({ label: p, value: p }))" />
		</div>

		<div v-if="failed" class="flex flex-col items-center gap-3 py-10 text-center">
			<p class="text-[13px] text-ch-ink-2">Could not load the overview.</p>
			<Button label="Try again" icon-left="lucide-refresh-cw" @click="load" />
		</div>

		<template v-else>
			<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
				<template v-if="showPay">
					<StatCard
						label="Gross Pay"
						icon="lucide-wallet"
						:loading="loading"
						:value="pay ? money(pay.gross.value) : '—'"
						:change="pay?.gross.delta"
						:sub="pay ? (pay.gross.count ? plural(pay.gross.count, 'salary slip') : 'No salary slips in this period') : 'Could not load salary slips'"
					/>
					<StatCard
						label="Net Pay"
						icon="lucide-banknote"
						:loading="loading"
						:value="pay ? money(pay.net.value) : '—'"
						:change="pay?.net.delta"
						:sub="pay ? (pay.gross.value ? `${money(pay.gross.value - pay.net.value)} deducted` : 'No salary slips in this period') : ''"
					/>
				</template>
				<StatCard
					label="Attendance"
					icon="lucide-calendar-check"
					:loading="loading"
					:value="att ? (att.marked ? `${formatNumber(att.rate, 1)}%` : '—') : '—'"
					:sub="att ? attendanceCaption : 'Could not load attendance'"
				/>
				<StatCard
					label="Leave Balance"
					icon="lucide-plane"
					:loading="loading"
					:value="leave ? plural(leave.remaining, 'day') : '—'"
					:sub="leave ? (leave.pending ? `${plural(leave.pending, 'day')} pending approval` : `Across ${leave.types.length} leave types`) : 'Could not load leave balances'"
				/>
			</div>

			<section v-if="showPay && pay?.points.some((p) => p.gross || p.net)">
				<h3 class="mb-1 text-[13px] font-medium text-ch-ink-2">Monthly Pay</h3>
				<p class="mb-3 text-[12px] text-ch-ink-3">Gross and net pay from submitted salary slips</p>
				<div class="flex h-40 items-end gap-1.5">
					<div
						v-for="p in pay.points"
						:key="p.title"
						class="flex h-full min-w-0 flex-1 flex-col items-center justify-end gap-1"
						:title="`${p.title}: gross ${money(p.gross)}, net ${money(p.net)}`"
					>
						<div class="flex w-full flex-1 items-end justify-center gap-0.5">
							<div class="w-1/3 rounded-t-2 bg-ch-line-2" :style="{ height: barHeight(p.gross) }" />
							<div class="w-1/3 rounded-t-2 bg-ch-green-dot" :style="{ height: barHeight(p.net) }" />
						</div>
						<span class="text-[11px] text-ch-ink-3">{{ p.label }}</span>
					</div>
				</div>
				<div class="mt-2 flex gap-4 text-[12px] text-ch-ink-3">
					<span class="flex items-center gap-1.5"><span class="size-2 rounded-full bg-ch-line-2" />Gross Pay</span>
					<span class="flex items-center gap-1.5"><span class="size-2 rounded-full bg-ch-green-dot" />Net Pay</span>
				</div>
			</section>

			<div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
				<section>
					<div class="mb-3 flex items-center justify-between">
						<h3 class="text-[13px] font-medium text-ch-ink-2">Attendance</h3>
						<RouterLink :to="`/attendance?employee=${encodeURIComponent(doc.name)}`" class="text-[13px] text-ch-ink-3 hover:text-ch-ink">
							View all
						</RouterLink>
					</div>
					<div v-if="att?.marked" class="flex flex-wrap gap-2">
						<div
							v-for="(count, status) in att.counts"
							:key="status"
							class="flex items-center gap-2 rounded-4 border border-ch-line px-3 py-2 text-[13px]"
						>
							<StatusBadge doctype="Attendance" :status="String(status)" />
							<span class="font-semibold tabular-nums">{{ count }}</span>
						</div>
					</div>
					<p v-else class="text-[13px] text-ch-ink-3">{{ loading ? "" : "No attendance marked in this period." }}</p>
				</section>

				<section>
					<h3 class="mb-3 text-[13px] font-medium text-ch-ink-2">Leave Balance</h3>
					<div v-if="leave?.types.length" class="flex flex-col gap-3">
						<div v-for="t in leave.types" :key="t.leave_type">
							<div class="flex items-center justify-between text-[13px]">
								<span class="truncate text-ch-ink-2">{{ t.leave_type }}</span>
								<span class="tabular-nums text-ch-ink">
									{{ formatNumber(t.remaining) }} <span class="text-ch-ink-3">of {{ formatNumber(t.total) }}</span>
								</span>
							</div>
							<div class="mt-1 h-1.5 overflow-hidden rounded-full bg-ch-subtle">
								<div
									class="h-full rounded-full bg-ch-green-dot"
									:style="{ width: `${t.total ? Math.min(100, (t.remaining / t.total) * 100) : 0}%` }"
								/>
							</div>
						</div>
					</div>
					<p v-else class="text-[13px] text-ch-ink-3">{{ loading ? "" : "No leave allocated." }}</p>
				</section>
			</div>

			<section v-if="pipelineCards.length">
				<h3 class="mb-3 text-[13px] font-medium text-ch-ink-2">Pending Items</h3>
				<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
					<component :is="c.route ? RouterLink : 'div'" v-for="c in pipelineCards" :key="c.label" :to="c.route" class="min-w-0">
						<StatCard compact :clickable="!!c.route" :label="c.label" :value="c.value" :sub="c.sub" class="w-full" />
					</component>
				</div>
			</section>
		</template>

		<section>
			<div class="mb-3 flex flex-wrap items-center justify-between gap-2">
				<h3 class="text-[13px] font-medium text-ch-ink-2">Recent Transactions</h3>
				<SegmentedTabs v-model="txType" :tabs="TX_TYPES" />
			</div>
			<div class="flex flex-col">
				<component
					:is="routeFor(row.doctype, row.name) ? RouterLink : 'div'"
					v-for="row in transactions"
					:key="`${row.doctype}:${row.name}`"
					:to="routeFor(row.doctype, row.name) || undefined"
					class="flex items-center gap-3 border-b border-ch-line py-2 text-[13px] last:border-0"
					:class="routeFor(row.doctype, row.name) ? 'hover:bg-ch-hover' : ''"
				>
					<span class="w-24 shrink-0 tabular-nums text-ch-ink-3">{{ formatDateShort(row.date) }}</span>
					<span class="min-w-0 flex-1 truncate">
						<span class="font-medium text-ch-ink">{{ row.type_label }}</span>
						<span class="text-ch-ink-3"> · {{ row.name }}</span>
					</span>
					<span class="shrink-0 tabular-nums text-ch-ink-2">
						{{ row.amount !== null ? formatCurrency(row.amount, row.currency) : row.days !== null ? plural(row.days, "day") : "" }}
					</span>
					<StatusBadge :doctype="row.doctype" :status="row.status" />
				</component>
				<p v-if="!transactions.length && !txLoading" class="text-[13px] text-ch-ink-3">No activity yet.</p>
			</div>
		</section>
	</div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { RouterLink } from "vue-router"
import { Button, Select } from "frappe-ui"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import StatCard from "@/components/StatCard.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { api } from "@/data/api"
import { formatCurrency, formatDate, formatDateShort, formatNumber } from "@/utils/format"
import { listRouteFor, routeFor } from "@/utils/routes"

/** The Employee "Overview" tab (overview_html), drawn from the data HRMS gives its Desk overview. */
const props = defineProps<{ doc: Record<string, any> }>()

const METHOD = "hrms.overrides.employee_overview"
const PERIODS = ["Current Fiscal Year", "Last 12 Months", "This Quarter", "Last Fiscal Year"]
const TX_TYPES = ["All", "Salary Slip", "Leave Application", "Expense Claim", "Employee Advance"].map((t) => ({ label: t, value: t }))

interface Figure {
	value: number
	count: number
	delta?: number | null
}
interface Overview {
	currency: string
	period_range: { from_date: string; to_date: string }
	permissions: { payroll: boolean }
	pay: { gross: Figure; net: Figure; points: { label: string; title: string; gross: number; net: number }[] } | null
	attendance: { counts: Record<string, number>; marked: number; days_worked: number; rate: number } | null
	leave: {
		types: { leave_type: string; remaining: number; total: number; taken: number; pending: number }[]
		remaining: number
		pending: number
	} | null
	pipeline: {
		leave_requests: Figure & { started: number }
		claims_awaiting: Figure
		claims_unpaid: Figure
		advances: Figure & { to_pay: number }
	} | null
}
interface Transaction {
	name: string
	doctype: string
	type_label: string
	date: string
	status: string
	amount: number | null
	days: number | null
	currency: string
}

const period = ref(PERIODS[0])
const data = ref<Overview | null>(null)
const loading = ref(false)
const failed = ref(false)
const txType = ref("All")
const transactions = ref<Transaction[]>([])
const txLoading = ref(false)

const pay = computed(() => data.value?.pay || null)
const att = computed(() => data.value?.attendance || null)
const leave = computed(() => data.value?.leave || null)
const showPay = computed(() => !data.value || data.value.permissions.payroll)
const maxPay = computed(() => Math.max(0, ...(pay.value?.points || []).map((p) => Math.max(p.gross, p.net))))

const attendanceCaption = computed(() => {
	const a = att.value
	if (!a) return ""
	if (!a.marked) return "No attendance marked in this period"
	const parts = [a.counts.Absent && `${a.counts.Absent} absent`, a.counts["On Leave"] && `${a.counts["On Leave"]} on leave`]
	return parts.filter(Boolean).join(" · ") || `${plural(a.days_worked, "day")} worked`
})

const pipelineCards = computed(() => {
	const pl = data.value?.pipeline
	if (!pl) return []
	const q = (extra: string) => `?employee=${encodeURIComponent(props.doc.name)}${extra}`
	const cards = [
		{
			label: "Leave Requests",
			value: plural(pl.leave_requests.value, "day"),
			sub: [plural(pl.leave_requests.count, "request"), pl.leave_requests.started && `${pl.leave_requests.started} already started`]
				.filter(Boolean)
				.join(" · "),
			list: "Leave Application",
			extra: "&status=Open",
		},
		{ label: "Claims Awaiting Approval", value: money(pl.claims_awaiting.value), sub: plural(pl.claims_awaiting.count, "claim"), list: "Expense Claim", extra: "" },
		{
			label: "Claims to Reimburse",
			value: money(pl.claims_unpaid.value),
			sub: `${plural(pl.claims_unpaid.count, "claim")} · approved, not paid`,
			list: "Expense Claim",
			extra: "",
		},
		{
			label: "Advances to Settle",
			value: money(pl.advances.value),
			sub: [plural(pl.advances.count, "advance"), pl.advances.to_pay && `${money(pl.advances.to_pay)} yet to be paid`].filter(Boolean).join(" · "),
			list: "Employee Advance",
			extra: "",
		},
	]
	// Linked where CentHR has a list page for the DocType
	return cards.map((c) => {
		const list = listRouteFor(c.list)
		return { label: c.label, value: c.value, sub: c.sub, route: list ? `${list}${q(c.extra)}` : undefined }
	})
})

function money(value: number) {
	return formatCurrency(value, data.value?.currency)
}

function plural(n: number, word: string) {
	return `${formatNumber(n)} ${Number(n) === 1 ? word : `${word}s`}`
}

function barHeight(value: number) {
	return maxPay.value ? `${Math.max(value ? 2 : 0, (value / maxPay.value) * 100)}%` : "0%"
}

async function load() {
	const employee = props.doc.name
	if (!employee) return
	loading.value = true
	failed.value = false
	try {
		const res = await api<Overview>(`${METHOD}.get_employee_overview`, { employee, period: period.value }, { silent: true })
		if (employee === props.doc.name) data.value = res
	} catch {
		failed.value = true
	} finally {
		loading.value = false
	}
}

async function loadTransactions() {
	const employee = props.doc.name
	if (!employee) return
	txLoading.value = true
	try {
		const rows = await api<Transaction[]>(
			`${METHOD}.get_employee_transactions`,
			{ employee, doc_type: txType.value, limit: 10 },
			{ silent: true }
		)
		if (employee === props.doc.name) transactions.value = rows || []
	} catch {
		transactions.value = []
	} finally {
		txLoading.value = false
	}
}

watch([() => props.doc.name, period], load, { immediate: true })
watch([() => props.doc.name, txType], loadTransactions, { immediate: true })
</script>
