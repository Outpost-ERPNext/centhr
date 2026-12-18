<template>
	<div class="flex flex-col gap-3 px-5 py-3">
		<div class="grid grid-cols-2 gap-2 xl:grid-cols-4">
			<TintedStatCard color="purple" icon="lucide-hand-coins" label="Pending advances" :value="`${advances.length}`" :sub="advances.length ? plural(employeeCount, 'employee') : undefined" :loading="loading" />
			<TintedStatCard icon="lucide-wallet" label="Unrecovered amount" :value="money(sum(advances, 'pending_amount'))" tone="amber" :loading="loading" />
			<TintedStatCard
				compact
				icon="lucide-alarm-clock"
				label="Due, not scheduled"
				:value="`${due.length}`"
				:tone="due.length ? 'red' : 'green'"
				:sub="due.length ? `${money(sum(due, 'recoverable_amount'))} to recover` : 'Nothing waits for recovery'"
				:loading="loading"
			/>
			<TintedStatCard color="teal" icon="lucide-circle-minus" label="Deductions this cycle" :value="money(sum(deductions, 'amount'))" :sub="plural(deductions.length, 'deduction')" :loading="loading" />
		</div>

		<section class="rounded-5 border border-ch-line bg-ch-surface">
			<header class="flex flex-wrap items-center gap-2 border-b border-ch-line px-3 py-2">
				<SegmentedTabs v-model="list" :tabs="[{ label: 'Pending advances', value: 'advances', count: advances.length }, { label: 'Deductions this cycle', value: 'deductions', count: deductions.length }]" />
				<button
					v-if="dashboard && scope.company && data"
					type="button"
					class="rounded-full"
					:title="`${recoveryNote} Click to change it in Payroll settings.`"
					@click="dashboard.openSettings()"
				>
					<StatusBadge pill :tone="data.auto_recovery ? 'green' : 'amber'" :status="`Auto-recovery ${data.auto_recovery ? 'on' : 'off'}`" />
				</button>
				<div class="ml-auto flex flex-wrap items-center gap-2">
					<div class="relative w-52">
						<span class="lucide-search pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
						<input
							v-model="term"
							type="search"
							:placeholder="list === 'advances' ? 'Search advances' : 'Search deductions'"
							aria-label="Search"
							class="h-7 w-full rounded-3 border-0 bg-ch-subtle pl-7 pr-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
						/>
					</div>
					<template v-if="canDeduct">
						<Button v-if="scope.company && due.length" size="sm" icon-left="lucide-hand-coins" :label="`Recover all due (${due.length})`" :loading="recoveringAll" @click="confirmRecoverAll" />
						<Button size="sm" variant="solid" icon-left="lucide-plus" label="Add deduction" @click="openDeductionForm()" />
					</template>
				</div>
			</header>

			<template v-if="list === 'advances'">
				<div class="flex flex-wrap items-center gap-1.5 px-3 pt-2">
					<button
						v-for="option in STATES"
						:key="option.key"
						type="button"
						class="rounded-full border px-2.5 py-0.5 text-[12px]"
						:class="state === option.key ? 'border-ch-primary font-medium text-ch-ink' : 'border-ch-line text-ch-ink-3 hover:text-ch-ink'"
						:aria-pressed="state === option.key"
						@click="state = option.key"
					>
						{{ option.label }} <span class="tabular-nums">{{ advances.filter(option.test).length }}</span>
					</button>
				</div>
				<DataTable
					class="pt-2"
					:columns="advanceColumns"
					:rows="shownAdvances"
					:sort-field="advanceSort.field.value"
					:sort-order="advanceSort.order.value"
					:loading="loading"
					:error="error"
					empty-icon="lucide-hand-coins"
					:empty-message="advances.length ? 'No advance matches' : 'No unrecovered advances'"
					min-width="1080px"
					@sort="advanceSort.toggle"
					@row-click="(row) => (quickView = row.name)"
				>
					<template #cell-employee_name="{ row }">
						<EmployeeCell :employee="row.employee" :name="row.employee_name" :detail="[row.employee, row.department].filter(Boolean).join(' · ')" />
					</template>
					<template #cell-name="{ row }">
						<div class="min-w-0">
							<div class="truncate text-ch-ink">{{ row.name }}</div>
							<div class="truncate text-[12px] text-ch-ink-3" :title="row.purpose">{{ row.purpose || "—" }}</div>
						</div>
					</template>
					<template #cell-due_date="{ row }">
						<StatusBadge pill :tone="ADVANCE_DUE_TONES[(row as PendingAdvance).due_status]" :status="row.due_status" />
						<div v-if="row.due_date" class="pl-1 text-[12px] text-ch-ink-3">{{ formatDateShort(row.due_date) }}</div>
					</template>
					<template #cell-recovered_amount="{ row }">
						<div>{{ formatCurrency(row.recovered_amount, row.currency) }}</div>
						<div class="text-[12px] text-ch-ink-3">of {{ formatCurrency(row.paid_amount, row.currency) }}</div>
					</template>
					<template #cell-pending_amount="{ row }">
						<span class="font-medium text-ch-amber-ink">{{ formatCurrency(row.pending_amount, row.currency) }}</span>
					</template>
					<template #cell-scheduled_amount="{ row }">
						<span v-if="row.scheduled_amount" class="text-ch-blue-ink">{{ formatCurrency(row.scheduled_amount, row.currency) }}</span>
						<span v-else class="text-ch-ink-3">Not scheduled</span>
					</template>
					<template #cell-actions="{ row }">
						<div class="flex justify-end gap-1.5" @click.stop>
							<Button v-if="canRecover(row as PendingAdvance)" size="sm" label="Recover" :tooltip="row.scheduled_amount ? 'Deduct more of it' : 'Choose how much to deduct'" @click="openDeductionForm(row.name)" />
							<Button size="sm" icon="lucide-eye" aria-label="View advance" tooltip="View advance" @click="quickView = row.name" />
						</div>
					</template>
				</DataTable>
			</template>

			<DataTable
				v-else
				class="pt-2"
				:columns="deductionColumns"
				:rows="shownDeductions"
				:sort-field="deductionSort.field.value"
				:sort-order="deductionSort.order.value"
				:loading="loading"
				empty-icon="lucide-circle-minus"
				:empty-message="term ? 'No deduction matches the search' : 'No deductions in this cycle'"
				min-width="1080px"
				@sort="deductionSort.toggle"
				@row-click="openDeduction"
			>
				<template #cell-employee_name="{ row }">
					<EmployeeCell :employee="row.employee" :name="row.employee_name" :detail="row.employee" />
				</template>
				<template #cell-kind="{ row }">
					<StatusBadge pill :tone="KIND_TONES[(row as CycleDeduction).kind]" :status="row.kind" />
				</template>
				<template #cell-ref_docname="{ row }">
					<span :class="row.ref_docname ? 'text-ch-ink' : 'text-ch-ink-3'">{{ row.ref_docname || "—" }}</span>
				</template>
				<template #cell-salary_slip="{ row }">
					<span :class="row.salary_slip ? 'text-ch-ink' : 'text-ch-ink-3'">{{ row.salary_slip || "Not on a slip yet" }}</span>
				</template>
				<template #cell-amount="{ row }">
					<span class="font-medium text-ch-red-ink">{{ formatCurrency(row.amount, row.currency) }}</span>
				</template>
			</DataTable>
		</section>
	</div>

	<AdvanceQuickView :name="quickView" :scope="scope" @close="quickView = null" @recover="recoverFromQuickView" />
	<DeductionDialog v-model:open="addOpen" :scope="scope" :advances="advances" :iou-component="data?.iou_component" :preselected="recovering" @saved="changed" />

	<DeductionQuickView :deduction="deduction" @close="deduction = null" />
</template>

<script setup lang="ts">
import { computed, inject, ref, watch } from "vue"
import { Button, dialog, toast } from "frappe-ui"
import DataTable, { type Column } from "@/components/DataTable.vue"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import TintedStatCard from "@/components/TintedStatCard.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { cycleLabel } from "@/data/payroll"
import AdvanceQuickView from "../AdvanceQuickView.vue"
import DeductionDialog from "./DeductionDialog.vue"
import DeductionQuickView from "./DeductionQuickView.vue"
import EmployeeCell from "./EmployeeCell.vue"
import {
	ADVANCE_DUE_TONES,
	DASHBOARD,
	deductionDates,
	getAdvances,
	recoverOverdueAdvances,
	useTabData,
	type AdvanceDetails,
	type CycleDeduction,
	type PendingAdvance,
	type Scope,
} from "@/data/payrollDashboard"
import { sortRows, useSort } from "@/data/clientTable"
import { can, loadPermissions } from "@/data/permissions"
import { formatCurrency, formatDateShort } from "@/utils/format"
import type { Tone } from "@/utils/status"

const props = defineProps<{ scope: Scope }>()
const dashboard = inject(DASHBOARD, null)
const { data, loading, error, reload } = useTabData(props.scope, getAdvances)

// Recovering an advance and adding a deduction both create an Additional Salary
loadPermissions(["Additional Salary"])
const canDeduct = computed(() => can("Additional Salary").create)

const KIND_TONES: Record<CycleDeduction["kind"], Tone> = { "Advance recovery": "blue", Recurring: "green", "One-time": "gray" }

const advances = computed(() => data.value?.advances || [])
const deductions = computed(() => data.value?.deductions || [])
const sum = (rows: Record<string, any>[], key: string) => rows.reduce((total, r) => total + (r[key] || 0), 0)
const plural = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`
// Totals are shown in the currency of the rows; the tab is about one company at a time in practice
const money = (value: number) => formatCurrency(value, advances.value[0]?.currency || deductions.value[0]?.currency)
const employeeCount = computed(() => new Set(advances.value.map((r) => r.employee)).size)

// One list at a time, each with the whole width
const list = ref<"advances" | "deductions">("advances")
const term = ref("")
watch(list, () => (term.value = ""))
const STATES: { key: string; label: string; test: (row: PendingAdvance) => boolean }[] = [
	{ key: "all", label: "All", test: () => true },
	{ key: "due", label: "Due, not scheduled", test: (r) => r.overdue && !r.recovery_scheduled },
	{ key: "scheduled", label: "Scheduled", test: (r) => r.recovery_scheduled },
	{ key: "later", label: "Not due yet", test: (r) => !r.overdue && !r.recovery_scheduled },
]
const state = ref("all")
/** Rows whose employee, ID or one of the other `keys` holds the search text. */
function search<T extends Record<string, any>>(rows: T[], text: string, keys: string[]) {
	const needle = text.trim().toLowerCase()
	return needle ? rows.filter((r) => ["employee", "employee_name", "name", ...keys].some((key) => String(r[key] || "").toLowerCase().includes(needle))) : rows
}
// Every column sorts; a column that shows a label sorts by the value behind it
const advanceSort = useSort()
const deductionSort = useSort()
const SORT_BY: Record<string, string> = { when: "sort_date" }
const shownAdvances = computed(() =>
	sortRows(search(advances.value.filter(STATES.find((s) => s.key === state.value)!.test), term.value, ["purpose", "department"]), advanceSort.field.value, advanceSort.order.value)
)
const shownDeductions = computed(() =>
	sortRows(
		search(deductions.value, term.value, ["salary_component", "kind", "ref_docname"]).map((d) => ({ ...d, sort_date: d.is_recurring ? d.from_date : d.payroll_date })),
		SORT_BY[deductionSort.field.value] || deductionSort.field.value,
		deductionSort.order.value
	)
)

const recoveryNote = computed(() => {
	if (!props.scope.company) return "Auto-recovery is set per company. Choose a company to see or change it."
	if (!data.value) return ""
	return data.value.auto_recovery
		? `When payroll is generated for ${props.scope.company}, overdue advances are deducted from that cycle's salary.`
		: `Overdue advances of ${props.scope.company} are deducted only when you recover them here.`
})

// Due in this cycle and not scheduled for deduction yet
const due = computed(() => advances.value.filter((r) => r.overdue && !r.recovery_scheduled))
const recoveringAll = ref(false)

/** The tab's figures and its badge both changed. */
async function changed() {
	dashboard?.reloadCounts()
	await reload()
}

function confirmRecoverAll() {
	dialog.confirm({
		title: "Recover all due advances",
		message: `Deduct ${due.value.length} overdue advances of ${props.scope.company} from the salaries of ${cycleLabel(props.scope.from, props.scope.to)}? Advances with an expense claim still in approval are skipped.`,
		confirmLabel: "Recover",
		onConfirm: async () => {
			recoveringAll.value = true
			try {
				const count = await recoverOverdueAdvances(props.scope)
				toast.success(`${count} deductions added to this cycle`)
				await changed()
			} finally {
				recoveringAll.value = false
			}
		},
	})
}

// The advance the deduction form opens with; none when HR picks it there
const recovering = ref<string | null>(null)
const canRecover = (row: PendingAdvance) => canDeduct.value && !!row.repay_unclaimed_amount_from_salary && row.recoverable_amount > 0
function openDeductionForm(advance: string | null = null) {
	recovering.value = advance
	addOpen.value = true
}

// Rows open on this page, as salary slips do; Desk is one click further
const quickView = ref<string | null>(null)
const deduction = ref<CycleDeduction | null>(null)
const addOpen = ref(false)

/** A deduction made for an advance shows that advance; any other deduction shows its own details. */
function openDeduction(row: Record<string, any>) {
	if (row.ref_doctype === "Employee Advance" && row.ref_docname) quickView.value = row.ref_docname
	else deduction.value = row as CycleDeduction
}

function recoverFromQuickView(advance: AdvanceDetails) {
	quickView.value = null
	openDeductionForm(advance.name)
}

const moneyColumn = (label: string, key: string): Column => ({ key, label, width: "minmax(110px,1fr)", align: "right", format: (v, r) => formatCurrency(v, r.currency), sortable: true })
const advanceColumns: Column[] = [
	{ key: "employee_name", label: "Employee", width: "minmax(200px,1.7fr)", sortable: true },
	{ key: "name", label: "Advance", width: "minmax(170px,1.4fr)", sortable: true },
	{ key: "due_date", label: "Due", width: "130px", sortable: true },
	moneyColumn("Recovered", "recovered_amount"),
	moneyColumn("Unrecovered", "pending_amount"),
	moneyColumn("Scheduled", "scheduled_amount"),
	{ key: "actions", label: "", width: "130px", align: "right" },
]
const deductionColumns: Column[] = [
	{ key: "employee_name", label: "Employee", width: "minmax(200px,1.8fr)", sortable: true },
	{ key: "salary_component", label: "Component", width: "minmax(140px,1.2fr)", sortable: true },
	{ key: "kind", label: "Type", width: "150px", sortable: true },
	{ key: "ref_docname", label: "Advance", width: "minmax(140px,1.1fr)", sortable: true },
	{ key: "when", label: "Payroll date", width: "minmax(110px,1fr)", format: (_, r) => deductionDates(r as CycleDeduction), sortable: true },
	{ key: "salary_slip", label: "Salary slip", width: "minmax(150px,1.2fr)", sortable: true },
	moneyColumn("Amount", "amount"),
]
</script>
