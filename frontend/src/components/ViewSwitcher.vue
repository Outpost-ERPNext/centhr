<template>
	<Dropdown :options="items" align="end">
		<Button :icon-left="current?.icon" icon-right="lucide-chevron-down" :label="`${current?.label || ''} view`" />
	</Dropdown>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { Button, Dropdown } from "frappe-ui"

export interface ListViewOption {
	value: string
	label: string
	icon: string
}

/** Switches between the views of a list page, like the view menu of a Desk list. */
const props = defineProps<{ views: ListViewOption[] }>()
const view = defineModel<string>({ required: true })

const current = computed(() => props.views.find((v) => v.value === view.value))
const items = computed(() =>
	props.views.map((v) => ({ label: `${v.label} view`, icon: v.icon, onClick: () => (view.value = v.value) }))
)
</script>
