<template>
	<DocPageShell
		doctype="KPI Template"
		list-label="KPI Template"
		:page="page"
		:title="page.doc.value.employee_name || page.doc.value.name"
		:subtitle="page.isNew ? '' : period"
		:link-filters="linkFilters"
		@change="onChange"
	>
		<template v-if="page.isNew" #before-form>
			<p class="text-[13px] text-ch-ink-3">
				The KPIs of one employee for one month. Every KPI needs a target, and the weights must add up to 100 before you submit: pick one and the rows below it share the rest. Submitting the template creates the KPI Result their
				line manager fills in.
			</p>
		</template>
		<template v-if="!page.isNew && !page.editing.value" #aside>
			<SummaryCard
				title="This month"
				:items="[
					{ label: 'Month', value: period },
					{ label: 'Line manager', value: managerName || page.doc.value.reviewer },
					{ label: 'Total weight', value: formatNumber(page.doc.value.total_weight || 0) },
					{ label: 'KPI Result', value: result ? resultLabel : 'Created on submit', route: result ? routeFor('KPI Result', result.name) : null },
				]"
			/>
		</template>
	</DocPageShell>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { useRoute } from "vue-router"
import DocPageShell from "@/components/DocPageShell.vue"
import SummaryCard from "@/components/SummaryCard.vue"
import { getEmployeeName, useEmployeeDetails } from "@/data/employeeDetails"
import { getList } from "@/data/list"
import { useDocPage } from "@/data/useDocPage"
import { formatNumber } from "@/utils/format"
import { balanceWeights, totalWeight } from "@/utils/kpiWeights"
import { routeFor } from "@/utils/routes"
import { docstatusLabel } from "@/utils/status"

const props = defineProps<{ name: string | null }>()

const result = ref<{ name: string; docstatus: number; overall_score: number } | null>(null)
const managerName = ref("")

// The KPI Dashboard opens a new template for an employee and a month it names in the address
const route = useRoute()
const fromDashboard = () => Object.fromEntries(["employee", "fiscal_year", "month"].filter((key) => typeof route.query[key] === "string").map((key) => [key, route.query[key]]))

const page = useDocPage("KPI Template", props.name, {
	defaults: fromDashboard,
	onLoaded: async (doc) => {
		if (page.isNew) {
			if (doc.employee) onChange("employee", doc.employee)
			return
		}
		const rows = await getList<{ name: string; docstatus: number; overall_score: number }>({
			doctype: "KPI Result",
			fields: ["name", "docstatus", "overall_score"],
			filters: [["kpi_template", "=", doc.name], ["docstatus", "!=", 2]],
			limit: 1,
			silent: true,
		}).catch(() => [])
		result.value = rows[0] || null
		managerName.value = doc.reviewer ? await getEmployeeName(doc.reviewer) : ""
	},
})

// The weights add up to 100 as HR picks them; the server works the total out again on save
watch(
	() => page.doc.value.items as Record<string, any>[] | undefined,
	(items, before) => {
		if (!page.editing.value || !items) return
		const balanced = before ? balanceWeights(items, before) : items
		if (balanced !== items) page.doc.value.items = balanced
		page.doc.value.total_weight = totalWeight(balanced)
		page.doc.value.remaining_weight = 100 - page.doc.value.total_weight
	}
)

const period = computed(() => [page.doc.value.month, page.doc.value.fiscal_year].filter(Boolean).join(" "))
const resultLabel = computed(() =>
	result.value?.docstatus === 1 ? `Submitted · ${formatNumber(result.value.overall_score, 2)}` : docstatusLabel(result.value?.docstatus || 0)
)

const { linkFilters, onChange } = useEmployeeDetails(page.doc, {
	employee_name: "employee_name",
	department: "department",
	designation: "designation",
	reviewer: "reports_to",
})
</script>
