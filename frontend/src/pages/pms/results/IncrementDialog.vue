<template>
	<Dialog :open="!!sheet" :title="`Increment of ${sheet?.employee_name || ''}`" size="sm" @update:open="(value) => !value && emit('close')">
		<form v-if="sheet" class="flex flex-col gap-3 text-[13px]" @submit.prevent="save(percent)">
			<FormControl v-model.number="percent" type="number" min="0" max="100" step="0.5" label="Increment %" autofocus />
			<dl class="grid grid-cols-3 gap-2 rounded-4 bg-ch-subtle px-3 py-2">
				<div v-for="item in effect" :key="item.label" class="min-w-0">
					<dt class="text-[12px] text-ch-ink-3">{{ item.label }}</dt>
					<dd class="truncate font-medium tabular-nums text-ch-ink" :title="item.value">{{ item.value }}</dd>
				</div>
			</dl>
			<p v-if="!sheet.old_ctc" class="text-ch-amber-ink">No submitted salary structure assignment, so the CTC is not known.</p>
		</form>
		<template #actions>
			<div class="flex items-center gap-2">
				<Button v-if="sheet?.set_increment_by_hand" label="Use the increment bands" :disabled="saving" @click="save(null)" />
				<Button class="ml-auto" label="Cancel" @click="emit('close')" />
				<Button variant="solid" label="Save" :disabled="!valid" :loading="saving" @click="save(percent)" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Dialog, FormControl, toast } from "frappe-ui"
import { setScoreSheetIncrement } from "@/data/pmsReview"
import { formatCurrency } from "@/utils/format"

/** HR's own increment for one employee, with the CTC it gives. */
const props = defineProps<{ sheet: Record<string, any> | null }>()
const emit = defineEmits<{ close: []; saved: [] }>()

const percent = ref<number | string>(0)
const saving = ref(false)
watch(
	() => props.sheet,
	(sheet) => (percent.value = sheet?.increment || 0)
)

const valid = computed(() => percent.value !== "" && Number(percent.value) >= 0 && Number(percent.value) <= 100)
const effect = computed(() => {
	const { old_ctc: before = 0, currency } = props.sheet || {}
	const impact = valid.value ? (before * Number(percent.value)) / 100 : 0
	return [
		{ label: "Old CTC", value: formatCurrency(before, currency) },
		{ label: "New CTC", value: formatCurrency(before + impact, currency) },
		{ label: "Impact", value: formatCurrency(impact, currency) },
	]
})

async function save(value: number | string | null) {
	if (value !== null && !valid.value) return
	saving.value = true
	try {
		await setScoreSheetIncrement(props.sheet!.name, value === null ? null : Number(value))
		toast.success("Increment saved")
		emit("saved")
		emit("close")
	} catch {
		// The api helper already showed the server's message
	} finally {
		saving.value = false
	}
}
</script>
