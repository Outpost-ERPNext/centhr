<template>
	<SalaryOverviewView :overview="overview" :columns="columns" hide-scope :selectable="canEditStructure">
		<template #actions="{ row }">
			<Button
				v-if="canEditStructure && !row.assignment && row.status === 'Active'"
				size="sm"
				variant="solid"
				icon-left="lucide-plus"
				label="Assign"
				tooltip="Assign a salary structure"
				@click="editStructure(row as SalaryRow)"
			/>
		</template>
		<template #bulk="{ rows }">
			<Button
				v-if="rows.some((r) => r.assignment)"
				size="sm"
				icon-left="lucide-layers"
				:label="`Change structure / base (${rows.filter((r) => r.assignment).length})`"
				@click="revise(rows)"
			/>
			<span v-else class="text-ch-ink-3">None of them has a salary structure yet</span>
		</template>
	</SalaryOverviewView>

	<SalaryStructureDialog v-model:open="structureOpen" :employee="structureRow" :default-date="scope.from" @saved="overview.load" />
	<SalaryStructureBulkDialog v-model:open="reviseOpen" :employees="revising" :default-date="scope.from" @saved="overview.load" />
</template>

<script setup lang="ts">
import { computed, ref } from "vue"
import { Button } from "frappe-ui"
import SalaryOverviewView from "@/components/SalaryOverviewView.vue"
import SalaryStructureBulkDialog from "@/components/SalaryStructureBulkDialog.vue"
import SalaryStructureDialog from "@/components/SalaryStructureDialog.vue"
import type { Scope } from "@/data/payrollDashboard"
import { can, loadPermissions } from "@/data/permissions"
import { COLUMNS, type SalaryRow } from "@/data/salaryOverview"
import type { SalaryOverview } from "@/data/useSalaryOverview"

/** The dashboard's employees with their structure and payroll status; it shares the dashboard's company and cycle. */
const props = defineProps<{ scope: Scope; overview: SalaryOverview }>()

// Who joined shows their joining date, who left their relieving date
const columns = computed(() => [
	COLUMNS.name,
	COLUMNS.employee_name,
	COLUMNS.department,
	COLUMNS.designation,
	...(props.overview.state.tile === "joined" ? [COLUMNS.date_of_joining] : []),
	...(props.overview.state.tile === "exited" ? [COLUMNS.relieving_date] : []),
	COLUMNS.salary_structure,
	COLUMNS.base,
	COLUMNS.effective_from,
	COLUMNS.slip_status,
	{ ...COLUMNS.actions, width: "220px" },
])

loadPermissions(["Salary Structure Assignment"])
// The assignment is submitted as it is made
const canEditStructure = computed(() => !!(can("Salary Structure Assignment").create && can("Salary Structure Assignment").submit))

const structureOpen = ref(false)
const structureRow = ref<SalaryRow | null>(null)
const reviseOpen = ref(false)
const revising = ref<SalaryRow[]>([])

function editStructure(row: SalaryRow) {
	structureRow.value = row
	structureOpen.value = true
}

function revise(rows: SalaryRow[]) {
	revising.value = rows.filter((r) => r.assignment)
	reviseOpen.value = true
}
</script>
