<template>
	<div class="filter-field w-[calc(50%-4px)] sm:w-44">
		<LinkField
			:doctype="doctype"
			:model-value="modelValue || null"
			:placeholder="placeholder"
			:filters="filters"
			:empty-option="allLabel"
			:clearable="clearable"
			size="sm"
			@update:model-value="$emit('update:modelValue', $event || '')"
		/>
	</div>
</template>

<script setup lang="ts">
import LinkField from "./fields/LinkField.vue"

withDefaults(
	defineProps<{
		doctype: string
		modelValue?: string
		placeholder: string
		filters?: Record<string, any>
		/** A first choice that clears the filter, such as "All Departments". */
		allLabel?: string
		clearable?: boolean
	}>(),
	{ clearable: true }
)
defineEmits<{ "update:modelValue": [value: string] }>()
</script>
