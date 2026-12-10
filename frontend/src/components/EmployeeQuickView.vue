<template>
	<QuickViewShell :open="!!employee" :loading="!data" @close="$emit('close')">
		<template #header>
			<template v-if="data">
				<Avatar :image="data.image || undefined" :label="data.employee_name" size="xl" shape="square" />
				<div class="min-w-0">
					<div class="flex flex-wrap items-center gap-2">
						<h3 class="truncate text-[16px] font-semibold leading-5">{{ data.employee_name }}</h3>
						<span class="rounded-full bg-white/10 px-2 py-0.5 text-[11.5px] font-medium tabular-nums">{{ data.name }}</span>
						<StatusBadge pill doctype="Employee" :status="data.status" />
					</div>
					<p class="mt-0.5 truncate text-[12.5px] text-white/60">
						{{ [data.designation, data.department, data.company].filter(Boolean).join(" · ") }}
					</p>
				</div>
				<QuickViewFigures :items="figures" />
			</template>
			<h3 v-else class="text-[16px] font-semibold leading-5">Employee</h3>
		</template>

		<template v-if="data">
			<div class="grid grid-cols-1 gap-3 md:grid-cols-2">
				<section v-for="group in groups" :key="group.title" class="rounded-5 border border-ch-line bg-ch-surface">
					<h4 class="flex items-center gap-2 border-b border-ch-line px-4 py-2.5 text-[13px] font-medium text-ch-ink">
						<span class="size-4 shrink-0 text-ch-ink-3" :class="group.icon" aria-hidden="true" />
						{{ group.title }}
						<StatusBadge v-if="group.badge" class="ml-auto" pill tone="red" :status="group.badge" />
					</h4>
					<dl class="px-4 py-1.5">
						<div v-for="item in group.items" :key="item.label" class="flex justify-between gap-3 py-1">
							<dt class="shrink-0 text-ch-ink-3">{{ item.label }}</dt>
							<dd class="truncate text-right" :class="item.warn ? 'font-medium text-ch-amber-ink' : 'text-ch-ink'" :title="item.value || undefined">{{ item.value || "—" }}</dd>
						</div>
					</dl>
				</section>
			</div>

			<div class="mt-1 flex flex-wrap items-center gap-2">
				<span class="lucide-receipt size-4 text-ch-ink-3" aria-hidden="true" />
				<h4 class="text-[13px] font-medium text-ch-ink">{{ from ? "Salary slip of this cycle" : "Latest salary slip" }}</h4>
				<template v-if="data.salary_slip">
					<span class="tabular-nums text-ch-ink-3">{{ data.salary_slip.name }}</span>
					<StatusBadge pill doctype="Salary Slip" :status="data.salary_slip.status" />
				</template>
			</div>
			<SalarySlipBreakdown v-if="slip" :slip="slip" />
			<p v-else-if="!data.salary_slip" class="rounded-5 border border-dashed border-ch-line px-4 py-5 text-center text-ch-ink-3">
				{{ from ? "No salary slip in this cycle yet" : "No salary slip yet" }}
			</p>
			<dl v-else class="grid grid-cols-2 gap-2 sm:grid-cols-4">
				<div v-for="item in slipSummary" :key="item.label" class="rounded-4 border border-ch-line px-3 py-2">
					<dt class="text-[10.5px] font-medium uppercase tracking-wide text-ch-ink-3">{{ item.label }}</dt>
					<dd class="truncate font-semibold tabular-nums text-ch-ink">{{ item.value }}</dd>
				</div>
			</dl>
		</template>

		<template v-if="data" #footer>
			<NetPayEquation
				v-if="data.salary_slip"
				:gross-pay="data.salary_slip.gross_pay"
				:total-deduction="data.salary_slip.total_deduction"
				:net-pay="data.salary_slip.net_pay"
				:currency="data.salary_slip.currency"
			/>
			<div class="ml-auto flex flex-wrap justify-end gap-2">
				<Button v-if="data.salary_slip" icon-left="lucide-receipt" label="Salary slip" :route="routeFor('Salary Slip', data.salary_slip.name)!" />
				<Button :variant="canAssign ? 'subtle' : 'solid'" icon-left="lucide-user" label="Employee master" :route="routeFor('Employee', data.name)!" />
				<Button v-if="canAssign" variant="solid" icon-left="lucide-plus" label="Assign structure" @click="structureOpen = true" />
				<Button v-else-if="canChange" icon-left="lucide-pencil" label="Change structure" @click="structureOpen = true" />
			</div>
		</template>
	</QuickViewShell>
	<SalaryStructureDialog v-model:open="structureOpen" :employee="structureEmployee" :default-date="from" @saved="onStructureSaved" />
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Avatar, Button } from "frappe-ui"
import NetPayEquation from "@/components/NetPayEquation.vue"
import QuickViewFigures from "@/components/QuickViewFigures.vue"
import QuickViewShell from "@/components/QuickViewShell.vue"
import SalaryStructureDialog from "@/components/SalaryStructureDialog.vue"
import SalarySlipBreakdown from "@/components/SalarySlipBreakdown.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { api } from "@/data/api"
import { METHOD, type SlipDetails } from "@/data/payrollDashboard"
import { can } from "@/data/permissions"
import { formatCurrency, formatDateShort } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import type { Tone } from "@/utils/status"

/** An employee at a glance, without leaving the list: base salary, payroll status, salary structure,
 * bank details, employment and the salary slip of the pay cycle (the latest slip when no cycle is given). */
const props = defineProps<{ employee: string | null; from?: string; to?: string }>()
const emit = defineEmits<{ close: []; changed: [] }>()

const data = ref<Record<string, any> | null>(null)
// The slip's days, earnings and deductions; they stay out when the user may not read the slip itself
const slip = ref<SlipDetails | null>(null)
watch(() => props.employee, load, { immediate: true })

async function load(employee: string | null) {
	data.value = slip.value = null
	if (!employee) return
	const result = await api("centhr.api.employee.get_quick_view", {
		employee,
		from_date: props.from || undefined,
		to_date: props.to || undefined,
	})
	if (props.employee !== employee) return
	data.value = result
	if (!result.salary_slip) return
	const details = await api<SlipDetails>(`${METHOD}.get_salary_slip_details`, { name: result.salary_slip.name }, { silent: true }).catch(() => null)
	if (props.employee === employee) slip.value = details
}

const money = (value: number, currency?: string) => formatCurrency(value, currency)

const baseSalary = computed(() => {
	const assignment = data.value!.assignment
	return assignment ? money(assignment.base, assignment.currency) : "—"
})
const payrollStatus = computed(() => data.value!.salary_slip?.status || "Pending")
const figures = computed<{ label: string; value: string; tone?: Tone }[]>(() => {
	const summary = data.value!.salary_slip
	return [
		{ label: "Monthly base", value: baseSalary.value },
		{ label: props.from ? "Cycle payroll" : "Latest payroll", value: payrollStatus.value },
		...(summary ? [{ label: "Net pay", value: money(summary.net_pay, summary.currency), tone: (summary.net_pay > 0 ? "green" : "red") as Tone }] : []),
	]
})
/** The slip in four figures, for a user who sees its totals but may not open it. */
const slipSummary = computed(() => {
	const summary = data.value!.salary_slip
	return [
		{ label: "Period", value: `${formatDateShort(summary.start_date)} → ${formatDateShort(summary.end_date)}` },
		{ label: "Gross pay", value: money(summary.gross_pay, summary.currency) },
		{ label: "Deductions", value: money(summary.total_deduction, summary.currency) },
		{ label: "Net pay", value: money(summary.net_pay, summary.currency) },
	]
})
// The assignment is submitted as it is made
const canSubmitStructure = () => !!(can("Salary Structure Assignment").create && can("Salary Structure Assignment").submit)
const canAssign = computed(() => !data.value!.assignment && data.value!.status === "Active" && canSubmitStructure())
const canChange = computed(() => !!data.value!.assignment && canSubmitStructure())

// Assign or change the structure here; the view then shows the new one
const structureOpen = ref(false)
const structureEmployee = computed(() => {
	const d = data.value
	if (!d) return null
	const assignment = d.assignment
	return {
		name: d.name,
		employee_name: d.employee_name,
		company: d.company,
		assignment: assignment?.name || null,
		salary_structure: assignment?.salary_structure || null,
		base: assignment?.base ?? null,
		currency: assignment?.currency || null,
		effective_from: assignment?.from_date || null,
	}
})

function onStructureSaved() {
	load(props.employee)
	emit("changed")
}

interface Group {
	title: string
	icon: string
	badge?: string
	items: { label: string; value?: string | null; warn?: boolean }[]
}

const groups = computed<Group[]>(() => {
	const d = data.value!
	const assignment = d.assignment
		return [
		{
			title: "Salary structure",
			icon: "lucide-layers",
			badge: assignment ? undefined : "Missing assignment",
			items: [
				{ label: "Structure name", value: assignment?.salary_structure || "None" },
				{ label: "Effective date", value: assignment && formatDateShort(assignment.from_date) },
			],
		},
		{
			title: "Banking & payment details",
			icon: "lucide-landmark",
			items: [
				{ label: "Bank name", value: d.bank_name || "Not configured", warn: !d.bank_name },
				{ label: "Account number", value: d.bank_ac_no },
				{ label: "Payment mode", value: d.salary_mode },
				{ label: "Payable account", value: d.payable_account },
			],
		},
		{
			title: "Employment details",
			icon: "lucide-briefcase",
			items: [
				{ label: "Joined", value: d.date_of_joining && formatDateShort(d.date_of_joining) },
				...(d.relieving_date ? [{ label: "Relieved", value: formatDateShort(d.relieving_date) }] : []),
				{ label: "Line manager", value: d.custom_no_line_manager ? "None" : d.reports_to_name || d.reports_to },
				{ label: "Grade", value: d.grade },
				{ label: "Branch", value: d.branch },
				{ label: "Employment type", value: d.employment_type },
			],
		},
		{
			title: "Contact",
			icon: "lucide-id-card",
			items: [
				{ label: "Work email", value: d.company_email },
				{ label: "Personal email", value: d.personal_email },
				{ label: "Mobile", value: d.cell_number },
			],
		},
	]
})
</script>
