<template>
	<span v-if="included" class="inline-flex items-center gap-1.5 tabular-nums text-ch-ink"><span class="lucide-check size-3.5 text-ch-green-ink" aria-hidden="true" />{{ weight || 0 }}%</span>
	<span v-else class="text-ch-ink-3">Not asked</span>
</template>

<script setup lang="ts">
/** Whether a kind of reviewer takes part in a department's 360 review, and what their reviews count for. */
defineProps<{ included: boolean; weight?: number | null }>()
</script>
