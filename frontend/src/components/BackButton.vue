<template>
	<button
		type="button"
		@click="goBack"
		class="inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-2 py-1.5 text-[13px] font-medium text-ink-gray-6 transition-colors duration-200 ease-in-out hover:bg-surface-gray-1 hover:text-[#16A34A] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#16A34A]/30"
	>
		<ChevronLeft class="size-4" />
		{{ __('Back') }}
	</button>
</template>
<script setup lang="ts">
import { ChevronLeft } from 'lucide-vue-next'
import { useRouter } from 'vue-router'

const router = useRouter()

function goBack() {
	if (router.options.history.state.back) {
		router.back()
	} else {
		router.push({ name: 'Courses' })
	}
}
</script>
