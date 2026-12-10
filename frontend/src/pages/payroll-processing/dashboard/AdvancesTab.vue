<template>
	<div class="flex flex-col gap-3 px-5 py-3">
		<div class="grid grid-cols-2 gap-2 xl:grid-cols-4">
			<StatCard icon="lucide-hand-coins" label="Pending advances" :value="`${advances.length}`" :sub="advances.length ? plural(employeeCount, 'employee') : undefined" :loading="loading" />
			<StatCard icon="lucide-wallet" label="Unrecovered amount" :value="money(sum(advances, 'pending_amount'))" tone="amber" :loading="loading" />
			<StatCard
				icon="lucide-alarm-clock"
				label="Due, not scheduled"
				:value="`${due.length}`"
				:tone="due.length ? 'red' : 'green'"
				:sub="due.length ? `${money(sum(due, 'pending_amount'))} to recover` : 'Nothing waits for recovery'"
				:loading="loading"
			/>
			<StatCard icon="lucide-circle-minus" label="Deductions this cycle" :value="money(sum(deductions, 'amount'))" :sub="plural(deductions.length, 'deduction')" :loading="loading" />
		</div>

		<div class="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-5 border border-ch-line bg-ch-surface px-4 py-2.5 text-[13px]">
			<span class="font-medium text-ch-ink">Advance recovery in payroll</span>
			<StatusBadge v-if="scope.company && data" pill :tone="data.auto_recovery ? 'green' : 'amber'" :status="`Auto-recovery ${data.auto_recovery ? 'active' : 'inactive'}`" />
			<span class="min-w-0 flex-1 basis-72 text-ch-ink-3">{{ recoveryNote }}</span>
			<Button
				v-if="dashboard"
				icon-left="lucide-settings"
				label="Configure in Payroll settings"
				:tooltip="scope.company ? undefined : 'Choose a company to see its payroll settings'"
				:disabled="!scope.company"
				@click="dashboard.openSettings()"
			/>
		</div>

		<TabPanel
			v-model:search="advanceSearch"
			title="Pending employee advances"
			icon="lucide-hand-coins"
			:count="advances.length"
			tone="amber"
			hint="Paid, not yet settled by an expense claim, a return or payroll"
			search-placeholder="Search advances"
		>
			<template #actions>
				<Button
					v-if="scope.company && canDeduct"
					size="sm"
					icon-left="lucide-hand-coins"
					:label="`Recover all due (${due.length})`"
					:disabled="!due.length"
					:loading="recoveringAll"
					@click="confirmRecoverAll"
				/>
			</template>
			<DataTable
				:columns="advanceColumns"
				:rows="shownAdvances"
				:sort-field="advanceSort.field.value"
				:sort-order="advanceSort.order.value"
				:loading="loading"
				:error="error"
				empty-icon="lucide-hand-coins"
				:empty-message="advanceSearch ? 'No advance matches the search' : 'No unrecovered advances'"
				min-width="1040px"
				@sort="advanceSort.toggle"
				@row-click="(row) => (quickView = row.name)"
			>
				<template #cell-employee_name="{ row }">
					<EmployeeCell :employee="row.employee" :name="row.employee_name" :detail="`${row.employee} · ${row.name}`" />
				</template>
				<template #cell-state="{ row }">
					<StatusBadge v-if="row.recovery_scheduled" pill tone="blue" status="Recovery scheduled" />
					<StatusBadge v-else pill :tone="ADVANCE_DUE_TONES[(row as PendingAdvance).due_status]" :status="row.due_status" />
				</template>
				<template #cell-pending_amount="{ row }">
					<span class="font-medium text-ch-amber-ink">{{ formatCurrency(row.pending_amount, row.currency) }}</span>
				</template>
				<template #cell-actions="{ row }">
					<div class="flex justify-end gap-1.5" @click.stop>
						<Button v-if="row.repay_unclaimed_amount_from_salary && !row.recovery_scheduled && canDeduct" size="sm" label="Recover" @click="startRecovery(row)" />
						<Button size="sm" icon-left="lucide-eye" label="View" @click="quickView = row.name" />
					</div>
				</template>
			</DataTable>
		</TabPanel>

		<TabPanel
			v-model:search="deductionSearch"
			title="Deductions this cycle"
			icon="lucide-circle-minus"
			:count="deductions.length"
			hint="Additional Salary deductions that payroll takes in this cycle"
			search-placeholder="Search deductions"
		>
			<template #actions>
				<Button v-if="canDeduct" size="sm" icon-left="lucide-plus" label="Add deduction" @click="addOpen = true" />
			</template>
			<DataTable
				:columns="deductionColumns"
				:rows="shownDeductions"
				:sort-field="deductionSort.field.value"
				:sort-order="deductionSort.order.value"
				:loading="loading"
				empty-icon="lucide-circle-minus"
				:empty-message="deductionSearch ? 'No deduction matches the search' : 'No deductions in this cycle'"
				min-width="1040px"
				@sort="deductionSort.toggle"
				@row-click="openDeduction"
			>
				<template #cell-employee_name="{ row }">
					<EmployeeCell :employee="row.employee" :name="row.employee_name" :detail="row.employee" />
				</template>
				<template #cell-kind="{ row }">
					<StatusBadge pill :tone="KIND_TONES[(row as CycleDeduction).kind]" :status="row.kind" />
				</template>
				<template #cell-salary_slip="{ row }">
					<span :class="row.salary_slip ? 'text-ch-ink' : 'text-ch-ink-3'">{{ row.salary_slip || "Not on a slip yet" }}</span>
				</template>
				<template #cell-amount="{ row }">
					<span class="font-medium text-ch-red-ink">{{ formatCurrency(row.amount, row.currency) }}</span>
				</template>
			</DataTable>
		</TabPanel>
	</div>

	<Dialog v-model:open="recoverOpen" title="Recover advance in payroll">
		<div class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				Deducts {{ recovering && formatCurrency(recovering.pending_amount, recovering.currency) }} from
				{{ recovering?.employee_name }}'s salary in this cycle, as an Additional Salary.
			</p>
			<LinkField v-model="component" doctype="Salary Component" label="Deduction component" required size="md" :filters="{ type: 'Deduction', disabled: 0 }" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="recoverOpen = false" />
				<Button variant="solid" label="Recover" :disabled="!component" :loading="saving" @click="recover" />
			</div>
		</template>
	</Dialog>

	<AdvanceQuickView :name="quickView" :scope="scope" @close="quickView = null" @recover="recoverFromQuickView" />
	<DeductionDialog v-model:open="addOpen" :scope="scope" :advances="advances" :iou-component="data?.iou_component" @saved="changed" />

	<DeductionQuickView :deduction="deduction" @close="deduction = null" />
</template>

<script setup lang="ts">
import { computed, inject, ref } from "vue"
import { Button, Dialog, dialog, toast } from "frappe-ui"
import DataTable, { type Column } from "@/components/DataTable.vue"
import LinkField from "@/components/fields/LinkField.vue"
import StatCard from "@/components/StatCard.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { cycleLabel } from "@/data/payroll"
import AdvanceQuickView from "../AdvanceQuickView.vue"
import DeductionDialog from "./DeductionDialog.vue"
import DeductionQuickView from "./DeductionQuickView.vue"
import EmployeeCell from "./EmployeeCell.vue"
import TabPanel from "./TabPanel.vue"
import {
	ADVANCE_DUE_TONES,
	DASHBOARD,
	deductionDates,
	getAdvances,
	recoverAdvance,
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

const advanceSearch = ref("")
const deductionSearch = ref("")
/** Rows whose employee, ID or one of the other `keys` holds the search text. */
function search<T extends Record<string, any>>(rows: T[], text: string, keys: string[]) {
	const term = text.trim().toLowerCase()
	return term ? rows.filter((r) => ["employee", "employee_name", "name", ...keys].some((key) => String(r[key] || "").toLowerCase().includes(term))) : rows
}
// Every column sorts; a column that shows a label sorts by the value behind it
const advanceSort = useSort()
const deductionSort = useSort()
const SORT_BY: Record<string, string> = { state: "due_status", when: "sort_date" }
const shownAdvances = computed(() =>
	sortRows(search(advances.value, advanceSearch.value, ["purpose"]), SORT_BY[advanceSort.field.value] || advanceSort.field.value, advanceSort.order.value)
)
const shownDeductions = computed(() =>
	sortRows(
		search(deductions.value, deductionSearch.value, ["salary_component", "kind", "ref_docname"]).map((d) => ({ ...d, sort_date: d.is_recurring ? d.from_date : d.payroll_date })),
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

const recoverOpen = ref(false)
const recovering = ref<Pick<PendingAdvance, "name" | "employee_name" | "pending_amount" | "currency"> | null>(null)
const component = ref<string | null>(null)
const saving = ref(false)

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
	startRecovery({ ...advance, pending_amount: advance.outstanding_amount })
}

function startRecovery(row: Record<string, any>) {
	recovering.value = row as PendingAdvance
	component.value = data.value?.iou_component || null
	recoverOpen.value = true
}

async function recover() {
	saving.value = true
	try {
		const name = await recoverAdvance(recovering.value!.name, component.value!, props.scope.to)
		toast.success(`Deduction ${name} added to this cycle`)
		recoverOpen.value = false
		await changed()
	} finally {
		saving.value = false
	}
}

const moneyColumn = (label: string, key: string): Column => ({ key, label, width: "minmax(110px,1fr)", align: "right", format: (v, r) => formatCurrency(v, r.currency), sortable: true })
const advanceColumns: Column[] = [
	{ key: "employee_name", label: "Employee", width: "minmax(200px,1.8fr)", sortable: true },
	{ key: "due_date", label: "Due date", width: "100px", format: (v) => (v ? formatDateShort(v) : "—"), sortable: true },
	{ key: "state", label: "Status", width: "160px", sortable: true },
	moneyColumn("Disbursed", "paid_amount"),
	moneyColumn("Recovered", "recovered_amount"),
	moneyColumn("Pending", "pending_amount"),
	{ key: "actions", label: "", width: "170px", align: "right" },
]
const deductionColumns: Column[] = [
	{ key: "employee_name", label: "Employee", width: "minmax(200px,1.8fr)", sortable: true },
	{ key: "salary_component", label: "Component", width: "minmax(140px,1.2fr)", sortable: true },
	{ key: "kind", label: "Type", width: "150px", sortable: true },
	{ key: "when", label: "Payroll date", width: "minmax(110px,1fr)", format: (_, r) => deductionDates(r as CycleDeduction), sortable: true },
	{ key: "salary_slip", label: "Salary slip", width: "minmax(150px,1.2fr)", sortable: true },
	moneyColumn("Amount", "amount"),
]
</script>
