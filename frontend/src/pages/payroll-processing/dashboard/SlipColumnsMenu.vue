<template>
	<Popover align="end">
		<template #trigger>
			<Button icon-left="lucide-columns-3" :label="`Columns (${chosen.length})`" />
		</template>
		<div class="flex w-72 flex-col gap-2 p-2 text-[13px]">
			<div class="flex flex-wrap gap-1">
				<Button v-for="preset in presets" :key="preset.label" size="sm" :label="preset.label" @click="chosen = available(preset.columns)" />
				<Button size="sm" variant="ghost" label="Clear" @click="chosen = []" />
			</div>
			<input
				v-model="search"
				type="search"
				placeholder="Find a column"
				aria-label="Find a column"
				class="h-7 w-full rounded-3 border-0 bg-ch-subtle px-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
			/>
			<div class="flex max-h-72 flex-col gap-2 overflow-y-auto">
				<section v-for="group in groups" :key="group.name">
					<h4 class="px-2 pb-0.5 text-[11px] font-medium uppercase tracking-wide text-ch-ink-3">{{ group.name }}</h4>
					<label v-for="option in group.options" :key="option.key" class="flex items-center gap-2 rounded-3 px-2 py-1 text-ch-ink hover:bg-ch-hover">
						<Checkbox :model-value="chosen.includes(option.key)" @update:model-value="toggle(option.key)" />
						<span class="truncate">{{ option.label }}</span>
					</label>
				</section>
				<p v-if="!groups.length" class="px-2 py-1 text-ch-ink-3">No column matches</p>
			</div>
		</div>
	</Popover>
</template>

<script setup lang="ts">
import { computed, ref } from "vue"
import { Button, Checkbox, Popover } from "frappe-ui"

export interface SlipColumnOption {
	key: string
	label: string
	group: string
}

/** The optional columns of the salary slip list, by group, with presets for common views. */
const props = defineProps<{ options: SlipColumnOption[]; presets: { label: string; columns: string[] }[] }>()
const chosen = defineModel<string[]>({ required: true })

const search = ref("")
const keys = computed(() => new Set(props.options.map((o) => o.key)))
/** A preset can name a column this cycle does not offer, such as Channel. */
const available = (columns: string[]) => columns.filter((key) => keys.value.has(key))

const groups = computed(() => {
	const term = search.value.trim().toLowerCase()
	const byGroup = new Map<string, SlipColumnOption[]>()
	for (const option of props.options) {
		if (term && !option.label.toLowerCase().includes(term)) continue
		byGroup.set(option.group, [...(byGroup.get(option.group) || []), option])
	}
	return [...byGroup].map(([name, options]) => ({ name, options }))
})

function toggle(key: string) {
	// Kept in the order of the options, so a column always shows in the same place
	const next = chosen.value.includes(key) ? chosen.value.filter((k) => k !== key) : [...chosen.value, key]
	chosen.value = props.options.map((o) => o.key).filter((k) => next.includes(k))
}
</script>
