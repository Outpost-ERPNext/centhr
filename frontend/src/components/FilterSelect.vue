<template>
	<div class="filter-field w-[calc(50%-4px)] sm:w-44">
		<Combobox
			v-if="searchable"
			class="w-full"
			trigger="button"
			:model-value="modelValue || ''"
			:options="selectOptions"
			:placeholder="`Search ${placeholder.toLowerCase()}`"
			size="sm"
			:aria-label="placeholder"
			@update:model-value="$emit('update:modelValue', ($event as string) || '')"
		/>
		<Select
			v-else
			:model-value="modelValue || ''"
			:options="selectOptions"
			:placeholder="placeholder"
			size="sm"
			:aria-label="placeholder"
			@update:model-value="$emit('update:modelValue', ($event as string) || '')"
		/>
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { Combobox, Select } from "frappe-ui"

const props = defineProps<{
	modelValue?: string
	options: (string | { label: string; value: string })[]
	placeholder: string
	/** A search box at the top of the list, for long lists such as employees. */
	searchable?: boolean
}>()
defineEmits<{ "update:modelValue": [value: string] }>()

const selectOptions = computed(() => [
	{ label: `All · ${props.placeholder}`, value: "" },
	...props.options.map((o) => (typeof o === "string" ? { label: o, value: o } : o)),
])
</script>
