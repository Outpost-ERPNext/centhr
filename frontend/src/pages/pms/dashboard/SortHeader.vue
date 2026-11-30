<template>
	<th class="cursor-pointer select-none hover:text-ch-ink" :aria-sort="active ? (order === 'asc' ? 'ascending' : 'descending') : 'none'" @click="$emit('sort')">
		<slot />
		<span class="ml-1 text-[10px]" :class="active ? 'text-ch-ink' : 'text-[#9ca3af]'">{{ active ? (order === "asc" ? "▲" : "▼") : "⇅" }}</span>
	</th>
</template>

<script setup lang="ts">
/** A column heading that sorts its table: ascending first, then descending. */
defineProps<{ active: boolean; order: "asc" | "desc" }>()
defineEmits<{ sort: [] }>()
</script>
