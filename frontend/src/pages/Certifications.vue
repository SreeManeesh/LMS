<template>
	<div class="w-full px-5 pt-4 pb-14 sm:px-8 lg:px-10">
		<div class="mx-auto w-full max-w-6xl">
			<div class="flex items-center justify-between gap-4">
				<BackButton />
				<router-link
					:to="{ name: 'CertifiedParticipants' }"
					class="text-[13px] font-medium text-[#16A34A] transition-colors duration-200 hover:text-[#15803D]"
				>
					{{ __('Certified Members') }}
				</router-link>
			</div>

			<div class="mt-6">
				<h1 class="text-3xl font-bold leading-tight text-ink-gray-9">
					{{ __('Certifications') }}
				</h1>
				<p class="mt-2 text-[15px] leading-6 text-ink-gray-6">
					{{
						__('Professional certifications in data privacy and compliance')
					}}
				</p>
			</div>

			<div
				class="mt-10 grid place-items-center rounded-xl border border-dashed border-outline-gray-3 bg-surface-base px-6 py-16 text-center"
			>
				<BadgeCheck class="size-10 text-ink-gray-4" />
				<h2 class="mt-4 text-lg font-semibold text-ink-gray-9">
					{{ __('Certifications are now courses') }}
				</h2>
				<p class="mt-2 max-w-md text-[15px] leading-6 text-ink-gray-6">
					{{
						__(
							'Every certification program is now available as a course. Browse them in the Courses section and start learning.'
						)
					}}
				</p>
				<router-link
					:to="{ name: 'Courses' }"
					class="mt-6 rounded-lg bg-[#16A34A] px-5 py-2.5 text-sm font-semibold text-white transition-colors duration-200 hover:bg-[#15803D]"
				>
					{{ __('Browse Courses') }}
				</router-link>
			</div>
		</div>
	</div>
</template>
<script setup lang="ts">
import { BadgeCheck } from 'lucide-vue-next'
import { usePageMeta } from 'frappe-ui'
import { sessionStore } from '@/stores/session'
import BackButton from '@/components/BackButton.vue'

const { brand } = sessionStore()

usePageMeta(() => {
	return {
		title: __('Certifications'),
		icon: brand.favicon,
	}
})
</script>
<style>
.cert-card {
	transition:
		transform 200ms ease,
		box-shadow 200ms ease;
}

.cert-card:hover {
	transform: translateY(-3px);
	box-shadow: var(--elevation-md);
}
</style>
