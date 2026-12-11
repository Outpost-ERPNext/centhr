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
			<section class="rounded-5 border border-ch-line bg-ch-surface p-4 sm:p-5">
				<div class="grid grid-cols-1 items-end gap-x-5 gap-y-3 md:grid-cols-2">
					<LinkField
						v-model="holidayList"
						doctype="Holiday List"
						label="Holiday list"
						placeholder="Take the dates from a holiday list"
						:filters="page.doc.value.company ? { company: page.doc.value.company } : undefined"
						@update:model-value="applyHolidayList"
					/>
					<div v-if="page.doc.value.company">
						<Button
							icon-left="lucide-calendar-check"
							label="Use active holiday list dates"
							:loading="findingActive"
							@click="useActiveHolidayList"
						/>
					</div>
				</div>
				<p class="mt-2 text-[12.5px] text-ch-ink-3">
					The leave period takes the holiday list's start and end dates. You can still change them.
				</p>
			</section>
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
import { Button, toast } from "frappe-ui"
import { computed, ref } from "vue"
import { useRoute } from "vue-router"
import DocPageShell from "@/components/DocPageShell.vue"
import LinkField from "@/components/fields/LinkField.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import SummaryCard from "@/components/SummaryCard.vue"
import { getCount, getList } from "@/data/list"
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

// Not a Leave Period field: only a source for the dates
const holidayList = ref<string | null>(null)
const findingActive = ref(false)

async function applyHolidayList(name: string | null) {
	if (!name) return
	const [row] = await getList({
		doctype: "Holiday List",
		fields: ["from_date", "to_date", "company"],
		filters: [["name", "=", name]],
		limit: 1,
		silent: true,
	}).catch(() => [])
	if (!row?.from_date || !row?.to_date) {
		toast.warning(`${name} has no start and end dates`)
		return
	}
	const d = page.doc.value
	d.from_date = row.from_date
	d.to_date = row.to_date
	if (!d.company && row.company) d.company = row.company
}

/** One holiday list per company is active (centhr.api.holiday_list). */
async function useActiveHolidayList() {
	const company = page.doc.value.company
	findingActive.value = true
	try {
		const [row] = await getList({
			doctype: "Holiday List",
			fields: ["name"],
			filters: [
				["company", "=", company],
				["is_active", "=", 1],
			],
			limit: 1,
			silent: true,
		}).catch(() => [])
		if (!row) {
			toast.warning(`${company} has no active holiday list`)
			return
		}
		holidayList.value = row.name
		await applyHolidayList(row.name)
	} finally {
		findingActive.value = false
	}
}

const title = computed(() => {
	const d = page.doc.value
	return d.from_date && d.to_date ? `${formatDateShort(d.from_date)} – ${formatDateShort(d.to_date)}` : d.name
})
</script>
