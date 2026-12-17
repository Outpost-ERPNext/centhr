<template>
	<div class="flex flex-col gap-3 px-5 py-3">
		<div class="flex flex-wrap items-center gap-2 rounded-5 border border-ch-line bg-ch-surface px-4 py-2 text-[13px]">
			<span class="lucide-calendar-days size-4 shrink-0 text-ch-ink-3" aria-hidden="true" />
			<span class="font-medium text-ch-ink">Period</span>
			<div class="w-36"><DatePicker v-model="draft.from" :format="pickerDateFormat()" size="sm" placeholder="From" aria-label="Period from" /></div>
			<span class="text-ch-ink-3">to</span>
			<div class="w-36"><DatePicker v-model="draft.to" :format="pickerDateFormat()" size="sm" placeholder="To" aria-label="Period to" /></div>
			<Button variant="solid" size="sm" icon-left="lucide-search" label="Apply" :disabled="!canApply" @click="apply" />
			<Button v-if="custom" size="sm" icon-left="lucide-undo-2" label="Reset to cycle" @click="reset" />
			<span class="ml-auto flex items-center gap-1.5 text-[12.5px] text-ch-ink-3">
				<span class="size-1.5 rounded-full" :style="{ background: `var(--ch-${custom ? 'amber' : 'green'}-dot)` }" />
				{{ custom ? "Custom period" : "Active cycle" }}
				<b class="text-ch-ink">{{ cycleLabel(period.from, period.to) }}</b>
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
			<StatCard compact icon="lucide-scale" label="Outstanding balance" :value="money(total('balance'))" :tone="total('balance') > 0 ? 'red' : 'green'" :loading="loading" />
			<StatCard compact icon="lucide-calendar-clock" label="Deadline status" :value="overallStatus" :tone="STATUS_TONES[overallStatus]" :sub="statusNote" :loading="loading" />
		</div>

		<!-- What payroll books to a liability account and nobody tracks yet, such as pension or ITF -->
		<section v-if="untracked.length" class="rounded-5 border border-ch-line bg-ch-surface text-[13px]">
			<header class="flex flex-wrap items-center gap-2 border-b border-ch-line px-4 py-2">
				<span class="lucide-circle-plus size-4 text-ch-amber-ink" aria-hidden="true" />
				<h3 class="font-medium text-ch-ink">{{ plural(untracked.length, "statutory component") }} not set up yet</h3>
				<span class="text-ch-ink-3">Payroll books them to a liability account, but no obligation tracks their payment.</span>
				<Button v-if="untracked.length > 1" class="ml-auto" size="sm" variant="solid" icon-left="lucide-plus" label="Add all" :loading="adding === 'all'" @click="confirmAddAll" />
			</header>
			<ul class="max-h-52 overflow-y-auto">
				<li v-for="row in untracked" :key="row.account" class="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-ch-line px-4 py-1.5 last:border-b-0">
					<span class="font-medium text-ch-ink">{{ row.suggestion.obligation_name }}</span>
					<span class="min-w-0 flex-1 truncate text-ch-ink-3" :title="`${row.components.join(', ')} → ${row.account}`">{{ row.account }}</span>
					<span class="tabular-nums text-ch-ink-2">{{ row.amount ? money(row.amount) : "Nothing this period" }}</span>
					<Button size="sm" label="Set up" :tooltip="`Suggested: ${row.suggestion.frequency}. You can change it before saving.`" @click="setUp(row)" />
				</li>
			</ul>
		</section>

		<TabPanel title="Statutory obligations" icon="lucide-shield" :count="obligations.length" hint="What the period's payroll accrued to each obligation's liability accounts, and what was remitted in the period">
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
				min-width="1080px"
				@sort="sort.toggle"
			>
				<template #cell-obligation_name="{ row }">
					<div class="flex min-w-0 items-center gap-2.5">
						<span class="flex size-7 shrink-0 items-center justify-center rounded-4 bg-ch-subtle text-ch-ink-3" aria-hidden="true">
							<span class="lucide-shield size-3.5" />
						</span>
						<div class="min-w-0">
							<div class="flex min-w-0 items-center gap-1.5">
								<span class="truncate font-medium text-ch-ink">{{ row.obligation_name }}</span>
								<button
									type="button"
									class="shrink-0 rounded-3 border border-ch-line px-1.5 text-[11.5px] font-medium text-ch-ink-2 hover:bg-ch-hover hover:text-ch-ink"
									title="The employees and salary components this amount comes from"
									@click="breakdown = row as Obligation"
								>
									Breakdown
								</button>
							</div>
							<div class="truncate text-[12px] text-ch-ink-3" :title="row.accounts.join('\n')">
								{{ row.frequency === "No deadline" ? "No deadline" : `${row.frequency} obligation` }} · {{ accountsNote(row as Obligation) }}
							</div>
						</div>
					</div>
				</template>
				<template #cell-accruals="{ row }">
					<button
						v-if="row.accruals.length"
						type="button"
						class="inline-flex items-center gap-1 rounded-3 border border-ch-line px-2 py-0.5 text-[12px] font-medium text-ch-ink-2 hover:bg-ch-hover hover:text-ch-ink"
						@click="vouchers = row.name"
					>
						<span class="lucide-file-text size-3" aria-hidden="true" />
						{{ plural(row.accruals.length, "voucher") }}
					</button>
					<span v-else class="text-ch-ink-3">—</span>
				</template>
				<template #cell-remitted="{ row }">
					<div class="flex flex-col items-end">
						<span :class="row.remitted ? 'text-ch-green-ink' : 'text-ch-ink-3'">{{ row.remitted ? formatCurrency(row.remitted, row.currency) : "—" }}</span>
						<button v-if="row.payments.length" type="button" class="text-[12px] text-ch-ink-3 hover:text-ch-ink hover:underline" @click="vouchers = row.name">
							{{ plural(row.payments.length, "payment voucher") }}
						</button>
						<span v-else class="text-[12px] italic text-ch-ink-3">Unpaid</span>
					</div>
				</template>
				<template #cell-balance="{ row }">
					<span class="font-medium" :class="row.balance > 0 ? (row.status === 'Overdue' ? 'text-ch-red-ink' : 'text-ch-amber-ink') : 'text-ch-ink-3'">
						{{ formatCurrency(row.balance, row.currency) }}
					</span>
				</template>
				<template #cell-deadline="{ row }">
					<div class="flex flex-col items-start gap-0.5">
						<span
							class="inline-flex h-[22px] items-center gap-1.5 rounded-full px-2 text-[12px] font-medium tabular-nums"
							:class="deadlineClass(row as Obligation)"
						>
							<span class="lucide-calendar-days size-3" aria-hidden="true" />
							{{ row.deadline ? formatDateShort(row.deadline) : "No deadline" }}
						</span>
						<span class="text-[12px] text-ch-ink-3">{{ deadlineNote(row as Obligation) }}</span>
					</div>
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
							icon-left="lucide-send"
							label="Request payment"
							:tooltip="row.open_request ? `Payment request ${row.open_request} is still open` : undefined"
							:disabled="!!row.open_request"
							@click="requesting = row as Obligation"
						/>
					</div>
				</template>
			</DataTable>
		</TabPanel>
	</div>

	<ObligationPaymentDialog :obligation="requesting" :period="period" @close="requesting = null" @requested="reload" />
	<ObligationConfigDialog v-model:open="configOpen" :company="scope.company" :suggestion="suggestion" @changed="refresh" />
	<ObligationBreakdownDialog :scope="period" :obligation="breakdown" @close="breakdown = null" />
	<ObligationVouchersDialog :obligation="shownVouchers" @close="vouchers = null" @changed="refresh" />
</template>

<script setup lang="ts">
import { computed, inject, reactive, ref, watch } from "vue"
import { Button, DatePicker, dialog, toast } from "frappe-ui"
import DataTable, { type Column } from "@/components/DataTable.vue"
import StatCard from "@/components/StatCard.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { sortRows, useSort } from "@/data/clientTable"
import { cycleLabel } from "@/data/payroll"
import { DASHBOARD, REQUEST_TONES, getCompliance, setUpObligations, useTabData, type Obligation, type Scope, type UntrackedAccount } from "@/data/payrollDashboard"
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
const money = (value: number) => formatCurrency(value, obligations.value[0]?.currency)
const total = (key: "payable" | "remitted" | "balance") => obligations.value.reduce((sum, o) => sum + (o[key] || 0), 0)
const overallStatus = computed(() => SEVERITY.find((s) => obligations.value.some((o) => o.status === s)) || "Settled")
const overdue = computed(() => obligations.value.filter((o) => o.status === "Overdue"))
const dueSoon = computed(() => obligations.value.filter((o) => o.status === "Due Soon"))
const statusNote = computed(() => {
	if (overdue.value.length) return `${overdue.value.length} overdue${dueSoon.value.length ? `, ${dueSoon.value.length} due soon` : ""}`
	if (dueSoon.value.length) return `${dueSoon.value.length} due within a week`
	return `For ${cycleLabel(period.from, period.to)}`
})

const deadlineClass = (row: Obligation) => `bg-ch-${STATUS_TONES[row.status]}-bg text-ch-${STATUS_TONES[row.status]}-ink`

/** "3 days late", "Due today", "Due in 12 days", or "Never overdue" without a deadline. */
function deadlineNote(row: Obligation) {
	if (row.status === "Settled") return "Settled"
	if (row.days_left === null) return "Never overdue"
	if (row.days_left < 0) return `${plural(-row.days_left, "day")} late`
	return row.days_left ? `Due in ${plural(row.days_left, "day")}` : "Due today"
}

/** The liability account, or the first one and how many more. */
const accountsNote = (row: Obligation) => (row.accounts.length > 1 ? `${row.accounts[0]} + ${row.accounts.length - 1} more` : row.accounts[0] || row.liability_account)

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
// Opens the form on a new obligation with these values; null opens the list
const suggestion = ref<Record<string, any> | null>(null)
function openConfig(values: Record<string, any> | null) {
	suggestion.value = values
	configOpen.value = true
}

const untracked = computed(() => data.value?.untracked || [])
const adding = ref<string | null>(null)
const setUp = (row: UntrackedAccount) => openConfig(row.suggestion)
function confirmAddAll() {
	dialog.confirm({
		title: "Add the missing obligations",
		message: `Add ${untracked.value.map((r) => r.suggestion.obligation_name).join(", ")} with their usual deadlines? You can change the deadline of each one under Configure obligations.`,
		confirmLabel: "Add all",
		onConfirm: async () => {
			adding.value = "all"
			try {
				const created = await setUpObligations(period, untracked.value.map((r) => r.account))
				toast.success(`${plural(created.length, "obligation")} added`)
				await refresh()
			} finally {
				adding.value = null
			}
		},
	})
}
const breakdown = ref<Obligation | null>(null)
const requesting = ref<Obligation | null>(null)
// By name, so the dialog follows the row when a request in it is approved and the tab reloads
const vouchers = ref<string | null>(null)
const shownVouchers = computed(() => obligations.value.find((o) => o.name === vouchers.value) || null)

const amount = (label: string, key: string): Column => ({ key, label, width: "minmax(105px,1fr)", align: "right", format: (v, r) => formatCurrency(v, r.currency), sortable: true })
const columns: Column[] = [
	{ key: "obligation_name", label: "Statutory obligation", width: "minmax(190px,2fr)", sortable: true },
	amount("Payable (Cr)", "payable"),
	{ key: "accruals", label: "Accrual vouchers", width: "110px" },
	amount("Remitted (Dr)", "remitted"),
	amount("Balance", "balance"),
	{ key: "deadline", label: "Due deadline", width: "120px", sortable: true },
	{ key: "actions", label: "", width: "245px", align: "right" },
]
</script>
