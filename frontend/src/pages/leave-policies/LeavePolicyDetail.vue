<template>
	<DocPageShell
		doctype="Leave Policy"
		list-label="Leave Policy"
		:page="page"
		:title="page.doc.value.title || page.doc.value.name"
		:subtitle="subtitle"
		:hidden-fields="['amended_from']"
		:link-filters="linkFilters"
	>
		<template #avatar>
			<span
				v-if="!page.isNew"
				class="flex size-10 shrink-0 items-center justify-center rounded-4 bg-ch-surface text-ch-ink-2 shadow-ch-xs"
			>
				<span class="lucide-scroll-text size-5" />
			</span>
		</template>
		<template #status>
			<StatusBadge v-if="!page.isNew" pill :status="docstatusLabel(page.docstatus.value)" />
		</template>
		<template v-if="page.editing.value" #before-form>
			<p class="text-[13px] text-ch-ink-3">
				Add the leave days each leave type gives in a year. Submit the policy to assign it to employees.
			</p>
		</template>
		<template v-if="!page.isNew && !page.editing.value" #aside>
			<SummaryCard
				title="Annual allocation"
				:items="[
					...(page.doc.value.leave_policy_details || []).map((row: Record<string, any>) => ({
						label: row.leave_type,
						value: `${formatNumber(row.annual_allocation)} d`,
					})),
					{ label: 'Total', value: `${formatNumber(total)} d` },
				]"
			/>
			<SummaryCard
				title="Usage"
				:items="[
					{
						label: 'Assigned employees',
						value: String(assignments),
						route: `/leave-policy-assignments?leave_policy=${encodeURIComponent(page.doc.value.name)}&state=1`,
					},
				]"
			/>
		</template>
	</DocPageShell>
</template>

<script setup lang="ts">
import { computed, ref } from "vue"
import DocPageShell from "@/components/DocPageShell.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import SummaryCard from "@/components/SummaryCard.vue"
import { getCount } from "@/data/list"
import { useReadableFields } from "@/data/permissions"
import { useDocPage } from "@/data/useDocPage"
import { formatNumber } from "@/utils/format"
import { docstatusLabel } from "@/utils/status"

const props = defineProps<{ name: string | null }>()
const assignments = ref(0)
const leaveTypeFields = useReadableFields("Leave Type")

// A company's policy holds that company's leave types and those with no company
const linkFilters = {
	"leave_policy_details.leave_type": (doc: Record<string, any>) =>
		doc.company && leaveTypeFields.readable("company") ? { company: ["in", [doc.company, ""]] } : undefined,
}

const page = useDocPage("Leave Policy", props.name, {
	onLoaded: async (doc) => {
		if (page.isNew) return
		assignments.value = await getCount(
			"Leave Policy Assignment",
			[["leave_policy", "=", doc.name], ["docstatus", "=", 1]],
			[],
			true
		).catch(() => 0)
	},
})

const total = computed(() =>
	(page.doc.value.leave_policy_details || []).reduce((sum: number, row: Record<string, any>) => sum + (Number(row.annual_allocation) || 0), 0)
)

const subtitle = computed(() => {
	const rows = page.doc.value.leave_policy_details || []
	if (page.isNew || !rows.length) return ""
	return `${rows.length} leave ${rows.length === 1 ? "type" : "types"} · ${formatNumber(total.value)} days a year`
})
</script>
