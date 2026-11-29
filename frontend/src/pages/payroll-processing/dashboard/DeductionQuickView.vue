<template>
	<Dialog :open="!!deduction" title="Salary deduction" @update:open="(value: boolean) => !value && $emit('close')">
		<dl v-if="deduction" class="text-[13px]">
			<div v-for="item in facts" :key="item.label" class="flex justify-between gap-3 py-1">
				<dt class="shrink-0 text-ch-ink-3">{{ item.label }}</dt>
				<dd class="truncate text-right text-ch-ink">{{ item.value || "—" }}</dd>
			</div>
		</dl>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button v-if="deduction?.salary_slip" icon-left="lucide-receipt" label="Salary slip" :route="routeFor('Salary Slip', deduction.salary_slip)!" />
				<Button icon-left="lucide-external-link" label="Open in Desk" @click="openDesk" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { Button, Dialog } from "frappe-ui"
import { deductionDates, type CycleDeduction } from "@/data/payrollDashboard"
import { formatCurrency } from "@/utils/format"
import { routeFor } from "@/utils/routes"

/** One salary deduction of the cycle at a glance; Desk is one click further. */
const props = defineProps<{ deduction: CycleDeduction | null }>()
defineEmits<{ close: [] }>()

const facts = computed(() => [
	{ label: "Employee", value: `${props.deduction!.employee_name} (${props.deduction!.employee})` },
	{ label: "Component", value: props.deduction!.salary_component },
	{ label: "Type", value: props.deduction!.kind },
	{ label: "Amount", value: formatCurrency(props.deduction!.amount, props.deduction!.currency) },
	{ label: props.deduction!.is_recurring ? "Deducted in every cycle of" : "Payroll date", value: deductionDates(props.deduction!) },
	{ label: "Salary slip", value: props.deduction!.salary_slip || "Not on a salary slip yet" },
	{ label: "Record", value: props.deduction!.name },
])

function openDesk() {
	window.open(`/desk/additional-salary/${encodeURIComponent(props.deduction!.name)}`, "_blank")
}
</script>
