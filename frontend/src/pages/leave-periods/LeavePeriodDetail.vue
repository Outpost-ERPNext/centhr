<template>
	<DocPageShell
		doctype="Leave Period"
		list-label="Leave Period"
		:page="page"
		:title="title"
		:subtitle="page.isNew ? '' : page.doc.value.company"
	>
		<template #avatar>
			<span
				v-if="!page.isNew"
				class="flex size-10 shrink-0 items-center justify-center rounded-4 bg-ch-surface text-ch-ink-2 shadow-ch-xs"
			>
				<span class="lucide-calendar-range size-5" />
			</span>
		</template>
		<template #status>
			<StatusBadge
				v-if="!page.isNew"
				pill
				:tone="page.doc.value.is_active ? 'green' : 'gray'"
				:status="page.doc.value.is_active ? 'Active' : 'Inactive'"
			/>
		</template>
		<template v-if="page.editing.value" #before-form>
			<p class="text-[13px] text-ch-ink-3">
				Leave policy assignments based on a leave period take their dates from it. Only active periods can be picked.
			</p>
		</template>
		<template v-if="!page.isNew && !page.editing.value" #aside>
			<SummaryCard
				title="Usage"
				:items="[
					{
						label: 'Policy assignments',
						value: String(assignments),
						route: `/leave-policy-assignments?leave_period=${encodeURIComponent(page.doc.value.name)}`,
					},
				]"
			/>
		</template>
	</DocPageShell>
</template>

<script setup lang="ts">
import { computed, ref } from "vue"
import { useRoute } from "vue-router"
import DocPageShell from "@/components/DocPageShell.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import SummaryCard from "@/components/SummaryCard.vue"
import { getCount } from "@/data/list"
import { useDocPage } from "@/data/useDocPage"
import { formatDateShort } from "@/utils/format"

const props = defineProps<{ name: string | null }>()
const route = useRoute()
const assignments = ref(0)

const page = useDocPage("Leave Period", props.name, {
	defaults: () => (route.query.company ? { company: route.query.company } : {}),
	onLoaded: async (doc) => {
		if (page.isNew) return
		assignments.value = await getCount("Leave Policy Assignment", [["leave_period", "=", doc.name], ["docstatus", "<", 2]], [], true).catch(
			() => 0
		)
	},
})

const title = computed(() => {
	const d = page.doc.value
	return d.from_date && d.to_date ? `${formatDateShort(d.from_date)} – ${formatDateShort(d.to_date)}` : d.name
})
</script>
