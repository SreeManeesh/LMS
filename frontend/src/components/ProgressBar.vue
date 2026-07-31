<template>
	<Tooltip :text="`${props.progress}%`">
		<div
			class="w-full bg-[#F3F4F6] rounded-full h-2"
			:class="$attrs.class"
		>
			<div
				class="bg-[#22C55E] rounded-full"
				:class="progressBarHeight"
				:style="{ width: progressBarWidth }"
			></div>
		</div>
	</Tooltip>
</template>

<script setup>
import { computed } from 'vue'
import { Tooltip } from 'frappe-ui'

const props = defineProps({
	progress: {
		type: Number,
		default: 0,
	},
	size: {
		type: String,
		default: 'sm',
	},
})

const progressBarWidth = computed(() => {
	const formattedPercentage = Math.min(Math.ceil(props.progress), 100)
	return `${formattedPercentage}%`
})

const progressBarHeight = computed(() => {
	if (props.size === 'sm') {
		return 'h-2'
	}
	if (props.size === 'md') {
		return 'h-2.5'
	}
	if (props.size === 'lg') {
		return 'h-3'
	}
})
</script>
