<template>
	<div class="inline-flex items-center">
		<Button
			size="sm"
			variant="outline"
			class="rounded-r-none"
			:icon="order === 'asc' ? 'lucide-arrow-up-narrow-wide' : 'lucide-arrow-down-wide-narrow'"
			:aria-label="order === 'asc' ? 'Ascending' : 'Descending'"
			:tooltip="order === 'asc' ? 'Ascending' : 'Descending'"
			@click="$emit('update:order', order === 'asc' ? 'desc' : 'asc')"
		/>
		<Dropdown :options="items" align="end">
			<Button size="sm" variant="outline" class="-ml-px rounded-l-none" icon-right="lucide-chevron-down">
				{{ currentLabel }}
			</Button>
		</Dropdown>
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { Button, Dropdown } from "frappe-ui"

/** Sort field and direction of a list, like the sort selector of a Desk list. */
const props = defineProps<{ options: { field: string; label: string }[]; field: string; order: "asc" | "desc" }>()
const emit = defineEmits<{ "update:field": [field: string]; "update:order": [order: "asc" | "desc"] }>()

const currentLabel = computed(() => props.options.find((o) => o.field === props.field)?.label || props.field)
const items = computed(() =>
	props.options.map((o) => ({ label: o.label, onClick: () => emit("update:field", o.field) }))
)
</script>
