<template>
	<PageHeader :crumbs="[{ label: 'Weight & 360° Assignment', route: '/pms/360-setup' }, { label: page.isNew ? 'New' : title }]">
		<template #actions><DocActions :page="page" /></template>
	</PageHeader>

	<div class="flex-1 overflow-y-auto">
		<div v-if="page.loading.value" class="flex justify-center py-20"><LoadingIndicator class="size-5 text-ch-ink-3" /></div>
		<p v-else-if="page.notFound.value" class="py-20 text-center text-sm text-ch-ink-2">{{ page.notFound.value }}</p>
		<div v-else class="flex flex-col gap-3 px-5 py-3">
			<div v-if="page.isNew" class="grid max-w-[760px] grid-cols-1 gap-3 sm:grid-cols-3">
				<LinkField v-model="doc.company" doctype="Company" label="Company" required size="md" />
				<LinkField v-model="doc.fiscal_year" doctype="Fiscal Year" label="Fiscal year" required size="md" />
				<FormControl v-model="doc.quarter" type="select" label="Quarter" :options="Object.keys(QUARTERS)" required />
			</div>
			<div v-else class="flex flex-wrap items-baseline gap-x-3">
				<h1 class="text-[16px] font-semibold text-ch-ink">{{ title }}</h1>
				<span class="text-[13px] text-ch-ink-3">{{ doc.company }} · {{ rows.length - pending.length }} of {{ rows.length }} departments submitted</span>
			</div>

			<div v-if="editing" class="flex flex-wrap items-center gap-2 text-[13px]">
				<Button size="sm" icon-left="lucide-plus" label="Add department" :disabled="!doc.company" @click="add([null])" />
				<Button size="sm" icon-left="lucide-list-plus" label="Add all departments" :disabled="!doc.company" :loading="adding" @click="addAll" />
				<Button v-if="rows.length > 1" size="sm" icon-left="lucide-copy" label="Use the first row's weights for all" @click="copyFirst" />
				<span class="text-ch-ink-3">Pick one weight and the other makes it up to 100.</span>
			</div>

			<div class="overflow-x-auto rounded-5 border border-ch-line bg-ch-surface">
				<table class="w-full min-w-[720px] text-left text-[13px]">
					<thead class="bg-ch-subtle text-ch-ink-3">
						<tr>
							<th class="w-12 px-3 py-1.5 font-normal">No.</th>
							<th class="px-2 py-1.5 font-normal">Department</th>
							<th class="w-[190px] px-2 py-1.5 font-normal">Line manager reviews</th>
							<th class="w-[190px] px-2 py-1.5 font-normal">Peers review</th>
							<th class="w-[90px] px-2 py-1.5 text-right font-normal">Total</th>
							<th class="w-[170px] px-2 py-1 text-right font-normal">
								<Button v-if="canSubmit && pending.length" size="sm" variant="solid" label="Submit All" :loading="submitting === 'all'" @click="confirmSubmit()" />
								<span v-else>Action</span>
							</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="(row, index) in rows" :key="index" class="border-t border-ch-line">
							<td class="px-3 py-1.5 text-ch-ink-3">{{ index + 1 }}</td>
							<td class="px-2 py-1">
								<LinkField v-if="editable(row)" :model-value="row.department" doctype="Department" :filters="departmentFilters" placeholder="Department" size="sm" @update:model-value="(v) => change(index, { department: v })" />
								<span v-else class="text-ch-ink">{{ row.department }}</span>
							</td>
							<td v-for="kind in KINDS" :key="kind.field" class="px-2 py-1">
								<div v-if="editable(row)" class="flex items-center gap-2">
									<Checkbox :model-value="!!row[kind.field]" :aria-label="`${kind.label} of row ${index + 1}`" @update:model-value="(v) => include(index, kind, !!v)" />
									<select
										:value="row[kind.field] ? Number(row[kind.weight]) : ''"
										:disabled="!row[kind.field] || !row[otherThan(kind).field]"
										:aria-label="`${kind.label} weight of row ${index + 1}`"
										class="h-7 w-24 rounded-3 border-0 bg-ch-subtle py-0 pl-2 pr-7 text-[13px] tabular-nums text-ch-ink disabled:opacity-50"
										@change="(e) => setWeight(index, kind, Number((e.target as HTMLSelectElement).value))"
									>
										<option v-if="!row[kind.field]" value="">—</option>
										<option v-for="weight in weightOptions(row[kind.weight])" :key="weight" :value="weight">{{ weight }}%</option>
									</select>
								</div>
								<WeightCell v-else :included="!!row[kind.field]" :weight="row[kind.weight]" />
							</td>
							<td class="px-2 py-1.5 text-right tabular-nums" :class="total(row) === 100 ? 'text-ch-ink' : 'font-medium text-ch-red-ink'">{{ total(row) }}%</td>
							<td class="px-2 py-1">
								<div class="flex items-center justify-end gap-1">
									<StatusBadge v-if="row.submitted" pill tone="green" status="Submitted" />
									<Button v-if="row.submitted && canSubmit" size="sm" variant="ghost" icon="lucide-lock-open" :aria-label="`Reopen ${row.department}`" tooltip="Reopen to change its weights" @click="confirmReopen(row)" />
									<Button v-if="!row.submitted && canSubmit" size="sm" label="Submit" :disabled="!row.department || total(row) !== 100" :loading="submitting === row.department" @click="confirmSubmit(row)" />
									<Button v-if="editable(row)" size="sm" variant="ghost" icon="lucide-trash-2" :aria-label="`Delete row ${index + 1}`" @click="doc.departments = rows.filter((_, i) => i !== index)" />
								</div>
							</td>
						</tr>
						<tr v-if="!rows.length">
							<td :colspan="6" class="px-3 py-8 text-center text-ch-ink-3">{{ doc.company ? "No departments yet" : "Choose a company, then add its departments" }}</td>
						</tr>
					</tbody>
				</table>
			</div>
			<p class="text-[12.5px] text-ch-ink-3">Only employees of submitted departments get a questionnaire for the quarter. Submitting makes a department's weights final.</p>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Checkbox, FormControl, LoadingIndicator, dialog, toast } from "frappe-ui"
import DocActions from "@/components/DocActions.vue"
import LinkField from "@/components/fields/LinkField.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import PageHeader from "@/components/layout/PageHeader.vue"
import WeightCell from "./WeightCell.vue"
import { getList } from "@/data/list"
import { QUARTERS, reopen360Department, submit360Departments } from "@/data/pmsReview"
import { useDocPage } from "@/data/useDocPage"

type Row = Record<string, any>
interface Kind {
	field: "superior" | "peers"
	weight: "superior_weight" | "peers_weight"
	label: string
}

const KINDS: Kind[] = [
	{ field: "superior", weight: "superior_weight", label: "Line manager" },
	{ field: "peers", weight: "peers_weight", label: "Peers" },
]
const WEIGHTS = [10, 20, 30, 40, 50, 60, 70, 80, 90]
/** A weight typed before there was a list stays choosable, and so does 100 for a reviewer who is alone. */
const weightOptions = (current: any) => [...new Set([...WEIGHTS, Number(current) || 0])].filter(Boolean).sort((a, b) => a - b)
const NEW_ROW = { doctype: "PMS 360 Degree Departments", superior: 1, superior_weight: 60, peers: 1, peers_weight: 40 }

const props = defineProps<{ name: string | null }>()
const page = useDocPage("PMS 360 Degree", props.name, {
	// Weights are picked right in the table, as long as a department is not submitted
	onLoaded: (loaded) => {
		if (!page.isNew && page.canEdit.value && loaded.departments?.some((row: Row) => !row.submitted)) page.startEdit()
	},
})
const { doc, editing } = page

const title = computed(() => `${doc.value.quarter} ${doc.value.fiscal_year}`)
const rows = computed<Row[]>(() => doc.value.departments || [])
const departmentFilters = computed(() => ({ is_group: 0, ...(doc.value.company ? { company: doc.value.company } : {}) }))
const total = (row: Row) => KINDS.reduce((sum, kind) => sum + (row[kind.field] ? Number(row[kind.weight]) || 0 : 0), 0)
const otherThan = (kind: Kind) => KINDS.find((other) => other !== kind)!

function change(index: number, values: Row) {
	doc.value.departments = rows.value.map((row, i) => (i === index ? { ...row, ...values } : row))
}

/** The other kind of reviewer makes up the rest, when it takes part. */
function setWeight(index: number, kind: Kind, weight: number) {
	const other = otherThan(kind)
	const shared = rows.value[index][other.field] && weight > 0 && weight < 100
	change(index, { [kind.weight]: weight, ...(shared ? { [other.weight]: 100 - weight } : {}) })
}

/** Alone, a kind of reviewer counts for everything; together they start from the usual shares. */
function include(index: number, kind: Kind, value: boolean) {
	const other = otherThan(kind)
	const both = value && rows.value[index][other.field]
	change(index, {
		[kind.field]: value ? 1 : 0,
		[kind.weight]: value ? (both ? NEW_ROW[kind.weight] : 100) : 0,
		...(rows.value[index][other.field] ? { [other.weight]: both ? NEW_ROW[other.weight] : 100 } : {}),
	})
}

const add = (departments: (string | null)[]) => (doc.value.departments = [...rows.value, ...departments.map((department) => ({ ...NEW_ROW, department }))])
const pending = computed(() => rows.value.filter((row) => !row.submitted))
const canSubmit = computed(() => !page.isNew && page.canEdit.value)
const editable = (row: Row) => editing.value && !row.submitted

// A new setup starts with every department of its company, as 60 and 40
watch(
	() => page.isNew && doc.value.company,
	(company, before) => {
		if (!company) return
		if (before) doc.value.departments = []
		addAll()
	}
)

const submitting = ref<string | null>(null)
function confirmSubmit(row?: Row) {
	dialog.confirm({
		title: row ? "Submit department" : "Submit all departments",
		message: `Submit the weights of ${row ? row.department : `${pending.value.length} departments`}? They are then final, and the employees can get a questionnaire.`,
		confirmLabel: row ? "Submit" : "Submit All",
		onConfirm: () => submit(row),
	})
}
async function submit(row?: Row) {
	submitting.value = row ? row.department : "all"
	try {
		// Submits what the table shows. Save has told why when it could not save.
		if (page.dirty.value) {
			await page.save()
			if (page.dirty.value) return
		}
		const count = await submit360Departments(doc.value.name, row ? [row.department] : undefined)
		toast.success(`${count} department${count === 1 ? "" : "s"} submitted`)
		editing.value = false
		await page.reload()
	} finally {
		submitting.value = null
	}
}
function confirmReopen(row: Row) {
	dialog.confirm({
		title: "Reopen department",
		message: `Reopen ${row.department} to change its weights? It can be reopened while none of its employees has a questionnaire.${page.dirty.value ? " Your unsaved changes are saved first." : ""}`,
		confirmLabel: "Reopen",
		onConfirm: async () => {
			if (page.dirty.value) {
				await page.save()
				if (page.dirty.value) return
			}
			await reopen360Department(doc.value.name, row.department)
			await page.reload()
		},
	})
}

function copyFirst() {
	const { superior, superior_weight, peers, peers_weight } = rows.value[0]
	doc.value.departments = rows.value.map((row) => (row.submitted ? row : { ...row, superior, superior_weight, peers, peers_weight }))
}

const adding = ref(false)
async function addAll() {
	adding.value = true
	try {
		const found = await getList<{ name: string }>({
			doctype: "Department",
			fields: ["name"],
			filters: [["company", "=", doc.value.company], ["is_group", "=", 0], ["disabled", "=", 0]],
			order_by: "name asc",
			limit: 0,
		})
		// A row still without a department gives way to the ones added
		doc.value.departments = rows.value.filter((row) => row.department)
		const have = new Set(rows.value.map((row) => row.department))
		const missing = found.map((department) => department.name).filter((name) => !have.has(name))
		add(missing)
		if (!missing.length) toast.info("Every department is listed already")
	} finally {
		adding.value = false
	}
}
</script>
