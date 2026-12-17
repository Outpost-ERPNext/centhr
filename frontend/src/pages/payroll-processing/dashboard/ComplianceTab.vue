<template>
	<div class="flex flex-col gap-3 px-5 py-3">
		<div class="flex flex-wrap items-center gap-2 rounded-5 border border-ch-line bg-ch-surface px-4 py-2 text-[13px]">
			<span class="lucide-calendar-days size-4 shrink-0 text-ch-ink-3" aria-hidden="true" />
			<span class="font-medium text-ch-ink">Period</span>
			<div class="w-36"><DatePicker v-model="draft.from" :format="pickerDateFormat()" size="sm" placeholder="From" aria-label="Period from" /></div>
			<span class="text-ch-ink-3">to</span>
			<div class="w-36"><DatePicker v-model="draft.to" :format="pickerDateFormat()" size="sm" placeholder="To" aria-label="Period to" /></div>
			<Button variant="solid" size="sm" icon-left="lucide-search" label="Apply Filter" :disabled="!canApply" @click="apply" />
			<Button size="sm" label="Reset to Cycle" :disabled="!custom && !canApply" @click="reset" />
			<span class="ml-auto flex items-center gap-1.5 text-[12.5px] text-ch-ink-3">
				<span class="size-1.5 rounded-full" :style="{ background: `var(--ch-${custom ? 'amber' : 'green'}-dot)` }" />
				{{ custom ? "Custom period" : "Active cycle" }}
				<b class="text-ch-ink">{{ periodLabel }}</b>
			</span>
		</div>

		<div
			v-if="urgency"
			role="alert"
			class="flex items-start gap-2 rounded-5 px-4 py-2.5 text-[13px]"
			:class="overdue.length ? 'bg-ch-red-bg text-ch-red-ink' : 'bg-ch-amber-bg text-ch-amber-ink'"
		>
			<span class="lucide-triangle-alert mt-0.5 size-4 shrink-0" aria-hidden="true" />
			<span>{{ urgency }}</span>
		</div>

		<div class="grid grid-cols-2 gap-2 xl:grid-cols-4">
			<StatCard compact icon="lucide-receipt-text" label="Total accrued (payable)" :value="money(total('payable'))" :loading="loading" />
			<StatCard compact icon="lucide-circle-check" label="Total remitted (paid)" :value="money(total('remitted'))" tone="green" :loading="loading" />
			<StatCard v-if="total('balance') < 0" compact icon="lucide-scale" label="Over-remitted (excess)" :value="`+${money(-total('balance'))}`" tone="amber" :loading="loading" />
			<StatCard v-else compact icon="lucide-scale" label="Outstanding balance" :value="money(total('balance'))" :tone="total('balance') > 0 ? 'red' : 'green'" :loading="loading" />
			<StatCard compact icon="lucide-calendar-clock" label="Deadline status" :value="overallStatus" :tone="STATUS_TONES[overallStatus]" :sub="statusNote" :loading="loading" />
		</div>

		<TabPanel title="Statutory obligations" icon="lucide-shield" :badge="periodLabel">
			<template #actions>
				<Button size="sm" icon-left="lucide-rotate-ccw" label="Refresh" :loading="loading" @click="refresh" />
				<Button size="sm" icon-left="lucide-settings" label="Configure obligations" @click="openConfig(null)" />
			</template>
			<p v-if="data?.no_access" class="px-4 py-6 text-center text-[13px] text-ch-ink-3">You need access to the general ledger to see statutory obligations.</p>
			<DataTable
				v-else
				:columns="columns"
				:rows="sortedObligations"
				:sort-field="sort.field.value"
				:sort-order="sort.order.value"
				:loading="loading"
				:error="error"
				:clickable="false"
				empty-icon="lucide-shield"
				empty-message="No statutory obligations set up. Use Configure obligations to add pension, tax and levies."
				min-width="1191px"
				@sort="sort.toggle"
			>
				<template #cell-obligation_name="{ row }">
					<div class="flex min-w-0 items-center gap-2.5">
						<span class="flex size-7 shrink-0 items-center justify-center rounded-4 bg-ch-blue-bg text-ch-blue-ink" aria-hidden="true">
							<span class="lucide-shield size-3.5" />
						</span>
						<div class="min-w-0">
							<div class="flex min-w-0">
								<button type="button" class="flex min-w-0 items-center gap-1 font-medium text-ch-blue-ink hover:underline" :title="`${row.obligation_name}\n${row.accounts.join('\n')}`" @click="openObligation(row as Obligation)">
									<span class="truncate">{{ row.obligation_name }}</span>
									<span class="lucide-external-link size-3 shrink-0" aria-hidden="true" />
								</button>
							</div>
							<div class="mt-0.5 flex items-center gap-1.5 text-[12px] text-ch-ink-3">
								{{ frequencyLabel(row as Obligation) }}
								<button type="button" :class="CHIP" class="!py-0" title="The employees and salary components this amount comes from" @click="breakdown = row as Obligation">Breakdown</button>
							</div>
						</div>
					</div>
				</template>
				<template #cell-accruals="{ row }">
					<a v-if="row.accruals.length === 1" :href="voucherRoute(row.accruals[0])" target="_blank" :class="CHIP" :title="row.accruals[0].voucher_no">
						<span class="lucide-file-text size-3" aria-hidden="true" />1 Voucher
					</a>
					<button v-else-if="row.accruals.length" type="button" :class="CHIP" @click="vouchers = row.name">
						<span class="lucide-file-text size-3" aria-hidden="true" />{{ row.accruals.length }} Vouchers
					</button>
					<span v-else class="text-ch-ink-3">—</span>
				</template>
				<template #cell-remitted="{ row }">
					<span :class="row.remitted ? 'font-medium text-ch-green-ink' : 'text-ch-ink-3'">{{ row.remitted ? money(row.remitted, row.currency) : "—" }}</span>
				</template>
				<template #cell-payments="{ row }">
					<a v-if="row.payments.length === 1" :href="voucherRoute(row.payments[0])" target="_blank" class="inline-block max-w-full truncate rounded-3 bg-ch-green-bg px-1 py-0.5 align-middle text-[11px] font-medium text-ch-green-ink hover:underline" :title="row.payments[0].voucher_no">{{ row.payments[0].voucher_no }}</a>
					<button v-else-if="row.payments.length" type="button" :class="CHIP" class="!text-ch-green-ink" @click="vouchers = row.name">
						<span class="lucide-file size-3" aria-hidden="true" />{{ row.payments.length }} Payments
					</button>
					<span v-else class="italic text-ch-ink-3">Unpaid</span>
				</template>
				<template #cell-balance="{ row }">
					<span v-if="row.balance < 0" class="inline-block rounded-3 bg-ch-amber-bg px-1.5 py-0.5 text-right text-[11.5px] font-medium leading-tight text-ch-amber-ink">Over-remitted<br />(+{{ money(-row.balance, row.currency) }})</span>
					<span v-else-if="row.balance" class="font-medium" :class="row.status === 'Overdue' ? 'text-ch-red-ink' : 'text-ch-amber-ink'">{{ money(row.balance, row.currency) }}</span>
					<StatusBadge v-else-if="row.payable" pill tone="green" status="Cleared" />
					<span v-else class="text-ch-ink-3">—</span>
				</template>
				<template #cell-deadline="{ row }">
					<span class="inline-flex h-[22px] items-center gap-1.5 whitespace-nowrap rounded-3 border px-2 text-[12px] font-medium tabular-nums" :class="deadlineClass(row as Obligation)" :title="deadlineNote(row as Obligation)">
						<span class="lucide-calendar-days size-3" aria-hidden="true" />{{ deadlineLabel(row as Obligation) }}
					</span>
				</template>
				<template #cell-actions="{ row }">
					<div class="flex items-center justify-end gap-1.5">
						<button v-if="row.requests.length" type="button" :title="`Payment requests of ${row.obligation_name}`" @click="vouchers = row.name">
							<StatusBadge pill :tone="REQUEST_TONES[(row as Obligation).requests[0].status]" :status="requestNote(row as Obligation)" />
						</button>
						<Button
							v-if="row.balance > 0"
							size="sm"
							variant="solid"
							icon-left="lucide-credit-card"
							label="Request Payment"
							:loading="settingUp === row.name"
							:tooltip="row.open_request ? `Payment request ${row.open_request} is still open` : undefined"
							:disabled="!!row.open_request || (!row.saved && !data?.can_set_up)"
							@click="requestPayment(row as Obligation)"
						/>
						<StatusBadge v-else-if="row.balance < 0" pill tone="amber" status="Over-remitted" />
						<StatusBadge v-else-if="row.payable" pill tone="green" status="Settled" />
						<span v-else class="text-ch-ink-3">—</span>
					</div>
				</template>
			</DataTable>
		</TabPanel>
	</div>

	<ObligationPaymentDialog :obligation="requesting" :period="period" @close="requesting = null" @requested="reload" />
	<ObligationConfigDialog v-model:open="configOpen" :company="scope.company" :record="configFor" @changed="refresh" />
	<ObligationBreakdownDialog :scope="period" :obligation="breakdown" @close="breakdown = null" />
	<ObligationVouchersDialog :obligation="shownVouchers" @close="vouchers = null" @changed="refresh" />
</template>

<script setup lang="ts">
import { computed, inject, reactive, ref, watch } from "vue"
import { Button, DatePicker } from "frappe-ui"
import DataTable, { type Column } from "@/components/DataTable.vue"
import StatCard from "@/components/StatCard.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { sortRows, useSort } from "@/data/clientTable"
import { cycleLabel, cycleMonth } from "@/data/payroll"
import { DASHBOARD, REQUEST_TONES, getCompliance, setUpObligations, useTabData, type Obligation, type Scope, type Voucher } from "@/data/payrollDashboard"
import { formatCurrency, formatDateShort, pickerDateFormat } from "@/utils/format"
import type { Tone } from "@/utils/status"
import ObligationBreakdownDialog from "./ObligationBreakdownDialog.vue"
import ObligationConfigDialog from "./ObligationConfigDialog.vue"
import ObligationPaymentDialog from "./ObligationPaymentDialog.vue"
import ObligationVouchersDialog from "./ObligationVouchersDialog.vue"
import TabPanel from "./TabPanel.vue"

const props = defineProps<{ scope: Scope }>()
const dashboard = inject(DASHBOARD, null)

// The tab starts on the dashboard's pay cycle; any other dates can be looked at, such as a quarter
const period = reactive<Scope>({ company: props.scope.company, from: props.scope.from, to: props.scope.to })
const draft = reactive({ from: props.scope.from, to: props.scope.to })
function reset() {
	Object.assign(period, { company: props.scope.company, from: props.scope.from, to: props.scope.to })
	Object.assign(draft, { from: props.scope.from, to: props.scope.to })
}
watch(() => [props.scope.company, props.scope.from, props.scope.to], reset)
const custom = computed(() => period.from !== props.scope.from || period.to !== props.scope.to)
const canApply = computed(() => !!draft.from && !!draft.to && draft.from <= draft.to && (draft.from !== period.from || draft.to !== period.to))
function apply() {
	Object.assign(period, { from: draft.from, to: draft.to })
}

const { data, loading, error, reload } = useTabData(period, getCompliance)

/** The tab's figures and the badge on its tab both follow the ledger. */
function refresh() {
	dashboard?.reloadCounts()
	return reload()
}

const STATUS_TONES: Record<Obligation["status"], Tone> = { Settled: "green", "On Track": "blue", "Due Soon": "amber", Overdue: "red" }
// Worst first, for the overall deadline card
const SEVERITY: Obligation["status"][] = ["Overdue", "Due Soon", "On Track", "Settled"]

const obligations = computed(() => data.value?.obligations || [])
const plural = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`
const money = (value: number, currency = obligations.value[0]?.currency) => formatCurrency(value, currency, true)
/** "December 2026" for the pay cycle, the dates for any others. */
const periodLabel = computed(() => (custom.value ? cycleLabel(period.from, period.to) : `${cycleMonth(period.to)} ${period.to.slice(0, 4)}`))
const total = (key: "payable" | "remitted" | "balance") => obligations.value.reduce((sum, o) => sum + (o[key] || 0), 0)
const overallStatus = computed(() => SEVERITY.find((s) => obligations.value.some((o) => o.status === s)) || "Settled")
const overdue = computed(() => obligations.value.filter((o) => o.status === "Overdue"))
const dueSoon = computed(() => obligations.value.filter((o) => o.status === "Due Soon"))
const statusNote = computed(() => {
	if (overdue.value.length) return `${overdue.value.length} overdue${dueSoon.value.length ? `, ${dueSoon.value.length} due soon` : ""}`
	if (dueSoon.value.length) return `${dueSoon.value.length} due within a week`
	return `For ${cycleLabel(period.from, period.to)}`
})

// The small outlined buttons and links of the table
const CHIP = "inline-flex shrink-0 items-center gap-1 rounded-3 border border-ch-line px-1.5 py-0.5 text-[11.5px] font-medium text-ch-ink-2 hover:bg-ch-hover hover:text-ch-ink"
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

const frequencyLabel = (row: Obligation) => (row.frequency === "No deadline" ? "No deadline" : `${row.frequency === "Yearly" ? "Annually" : row.frequency} Obligation`)

/** "07-Jan-2027" for a monthly one, else its rule: "Jul & Dec", "Qtr end Mar-2027" or "Annually (Mar)". */
function deadlineLabel(row: Obligation) {
	if (!row.deadline) return "Nil"
	const [year, month, day] = row.deadline.split("-")
	const months = (row.due_months || "").split(",").map((m) => MONTHS[Number(m) - 1]).filter(Boolean)
	if (row.frequency === "Yearly") return `Annually (${months.join(", ")})`
	if (row.frequency === "Bi-Annually") return months.join(" & ")
	if (row.frequency === "Quarterly") return `${row.due_months === "3,6,9,12" ? "Qtr end " : ""}${MONTHS[Number(month) - 1]}-${year}`
	return `${day}-${MONTHS[Number(month) - 1]}-${year}`
}

function deadlineClass(row: Obligation) {
	if (row.status === "Overdue" || row.status === "Due Soon") {
		const tone = row.status === "Overdue" ? "red" : "amber"
		return `border-transparent bg-ch-${tone}-bg text-ch-${tone}-ink`
	}
	return !row.deadline || row.frequency === "Monthly" ? "border-ch-line text-ch-ink-2" : "border-transparent bg-ch-blue-bg text-ch-blue-ink"
}

/** Desk opens a voucher by the slug of its DocType. */
const voucherRoute = (voucher: Voucher) => `/desk/${voucher.voucher_type.toLowerCase().replace(/ /g, "-")}/${encodeURIComponent(voucher.voucher_no)}`

/** "3 days late", "Due today", "Due in 12 days", or "Never overdue" without a deadline. */
function deadlineNote(row: Obligation) {
	if (row.balance < 0) return "Over-remitted"
	if (row.status === "Settled") return "Settled"
	if (row.days_left === null) return "Never overdue"
	if (row.days_left < 0) return `${plural(-row.days_left, "day")} late`
	return row.days_left ? `Due in ${plural(row.days_left, "day")}` : "Due today"
}

const sort = useSort()
const sortedObligations = computed(() => sortRows(obligations.value, sort.field.value, sort.order.value))

const named = (rows: Obligation[]) => rows.map((o) => `${o.obligation_name} (${deadlineNote(o).toLowerCase()})`).join(", ")
/** What needs paying first, in one sentence. */
const urgency = computed(() => {
	const late = overdue.value.length ? `${plural(overdue.value.length, "obligation")} past the deadline: ${named(overdue.value)}.` : ""
	const soon = dueSoon.value.length ? `${plural(dueSoon.value.length, "obligation")} due within a week: ${named(dueSoon.value)}.` : ""
	return [late, soon].filter(Boolean).join(" ")
})

/** "Pending approval", or "3 requests · Paid" when the obligation has had several. */
function requestNote(row: Obligation) {
	const latest = row.requests[0].status
	return row.requests.length > 1 ? `${row.requests.length} requests · ${latest}` : `Payment ${latest.toLowerCase()}`
}

const configOpen = ref(false)
// The obligation whose form opens: its name, or the values of one to set up; null opens the list
const configFor = ref<Record<string, any> | null>(null)
function openConfig(values: Record<string, any> | null) {
	configFor.value = values
	configOpen.value = true
}
function openObligation(row: Obligation) {
	if (row.saved) return openConfig({ name: row.name })
	const { obligation_name, company, liability_account, accounts, frequency, due_rule, working_days, due_day, due_months } = row
	openConfig({ obligation_name, company, liability_account, accounts, frequency, due_rule, working_days: working_days || 7, due_day, due_months, disabled: 0 })
}

const settingUp = ref<string | null>(null)
/** A request belongs to a saved obligation, so a suggested one is saved first. */
async function requestPayment(row: Obligation) {
	if (row.saved) return (requesting.value = row)
	settingUp.value = row.name
	try {
		const [name] = await setUpObligations(period, [row.name])
		await refresh()
		requesting.value = obligations.value.find((o) => o.name === name) || null
	} finally {
		settingUp.value = null
	}
}
const breakdown = ref<Obligation | null>(null)
const requesting = ref<Obligation | null>(null)
// By name, so the dialog follows the row when a request in it is approved and the tab reloads
const vouchers = ref<string | null>(null)
const shownVouchers = computed(() => obligations.value.find((o) => o.name === vouchers.value) || null)

const amount = (label: string, key: string, width: string): Column => ({ key, label, width, align: "right", format: (v, r) => (v ? money(v, r.currency) : "—"), sortable: true })
const columns: Column[] = [
	{ key: "obligation_name", label: "Statutory obligation", width: "minmax(227px,2fr)", sortable: true },
	amount("Payable (Cr)", "payable", "minmax(108px,1fr)"),
	{ key: "accruals", label: "Accrual vouchers", width: "104px" },
	amount("Remitted (Dr)", "remitted", "minmax(108px,1fr)"),
	{ key: "payments", label: "Payment details", width: "130px" },
	amount("Balance", "balance", "minmax(112px,1fr)"),
	{ key: "deadline", label: "Due deadline", width: "138px", sortable: true },
	{ key: "actions", label: "Actions", width: "156px", align: "right" },
]
</script>
