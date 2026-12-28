<template>
	<div class="w-[calc(50%-4px)] sm:w-36">
		<DatePicker v-model="value" :format="pickerDateFormat()" size="sm" :placeholder="label" :aria-label="label" />
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { DatePicker } from "frappe-ui"
import { pickerDateFormat } from "@/utils/format"

defineProps<{ label: string }>()
const model = defineModel<string>({ required: true })
const value = computed({ get: () => model.value, set: (date) => (model.value = date || "") })
</script>
