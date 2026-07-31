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

			<section v-for="group in groups" :key="group.level" class="mt-10">
				<div class="flex items-center gap-2.5">
					<span
						class="grid size-8 shrink-0 place-items-center rounded-lg"
						:class="group.badgeClass"
					>
						<BadgeCheck class="size-4" />
					</span>
					<h2 class="text-lg font-semibold leading-6 text-ink-gray-9">
						{{ __(group.level) }}
					</h2>
					<span class="text-[13px] leading-4 text-ink-gray-5">
						{{ group.items.length }}
					</span>
				</div>

				<div
					class="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3"
				>
					<article
						v-for="cert in group.items"
						:key="cert.code"
						class="cert-card flex flex-col rounded-lg border border-outline-gray-2 bg-surface-base p-5 shadow-sm"
					>
						<div class="flex items-start justify-between gap-3">
							<span
								class="text-xs font-semibold uppercase tracking-wide text-ink-gray-4"
							>
								{{ cert.code }}
							</span>
							<span
								class="shrink-0 rounded-full px-2.5 py-1 text-xs font-medium"
								:class="group.badgeClass"
							>
								{{ __(group.shortLabel) }}
							</span>
						</div>
						<h3
							class="mt-3 text-[15px] font-semibold leading-5 text-ink-gray-9"
						>
							{{ cert.name }}
						</h3>
						<div
							class="mt-auto flex items-center justify-between gap-3 pt-5"
						>
							<span
								class="flex items-center gap-1.5 text-[13px] text-ink-gray-6"
							>
								<Clock class="size-4 shrink-0 text-ink-gray-5" />
								{{ cert.duration }}
							</span>
							<span class="text-base font-bold text-[#16A34A]">
								{{ formatPrice(cert.price) }}
							</span>
						</div>
					</article>
				</div>
			</section>
		</div>
	</div>
</template>
<script setup lang="ts">
import { BadgeCheck, Clock } from 'lucide-vue-next'
import { usePageMeta } from 'frappe-ui'
import { sessionStore } from '@/stores/session'
import BackButton from '@/components/BackButton.vue'

const { brand } = sessionStore()

interface Certification {
	code: string
	name: string
	level: 'Micro Certificate' | 'Professional Certificate' | 'Advanced Certificate'
	duration: string
	price: number
}

const certifications: Certification[] = [
	{
		code: 'PD-MC01',
		name: 'Proteccio Certified Website Compliance Specialist (PCWCS)',
		level: 'Micro Certificate',
		duration: '4 Hours',
		price: 4999,
	},
	{
		code: 'PD-MC02',
		name: 'Proteccio Certified Cookie Compliance Specialist (PCCCS)',
		level: 'Micro Certificate',
		duration: '4 Hours',
		price: 4999,
	},
	{
		code: 'PD-MC03',
		name: 'Proteccio Certified Privacy Notice Specialist (PCPNS)',
		level: 'Micro Certificate',
		duration: '4 Hours',
		price: 5999,
	},
	{
		code: 'PD-MC04',
		name: 'Proteccio Certified Data Retention Specialist (PCDRS)',
		level: 'Micro Certificate',
		duration: '6 Hours',
		price: 6999,
	},
	{
		code: 'PD-MC05',
		name: 'Proteccio Certified Privacy Risk Assessment Specialist (PCPRAS)',
		level: 'Micro Certificate',
		duration: '6 Hours',
		price: 7999,
	},
	{
		code: 'PD-MC06',
		name: 'Proteccio Certified GDPR & DPDPA Essentials (PCGDE)',
		level: 'Micro Certificate',
		duration: '6 Hours',
		price: 8999,
	},
	{
		code: 'PD-PC01',
		name: 'Proteccio Certified Governance, Risk & Compliance Professional (PCGRCP)',
		level: 'Professional Certificate',
		duration: '10 Hours',
		price: 14999,
	},
	{
		code: 'PD-PC02',
		name: 'Proteccio Certified Privacy Operations Professional (PCPOP)',
		level: 'Professional Certificate',
		duration: '15 Hours',
		price: 24999,
	},
	{
		code: 'PD-PC03',
		name: 'Proteccio Certified Information Governance Professional (PCIGP)',
		level: 'Professional Certificate',
		duration: '15 Hours',
		price: 24999,
	},
	{
		code: 'PD-PC04',
		name: 'Proteccio Certified Privacy Compliance Manager (PCPCM)',
		level: 'Professional Certificate',
		duration: '20 Hours',
		price: 49999,
	},
	{
		code: 'PD-PC05',
		name: 'Proteccio Certified Data Privacy Professional (PCDPP)',
		level: 'Professional Certificate',
		duration: '20 Hours',
		price: 49999,
	},
	{
		code: 'PD-PC06',
		name: 'Proteccio Certified Privacy Auditor (PCPA)',
		level: 'Professional Certificate',
		duration: '20 Hours',
		price: 49999,
	},
	{
		code: 'PD-AC01',
		name: 'Proteccio Certified Data Protection Officer (PCDPO)',
		level: 'Advanced Certificate',
		duration: '40 Hours',
		price: 69999,
	},
	{
		code: 'PD-AC02',
		name: 'Proteccio Certified Enterprise Privacy Risk Manager (PCEPRM)',
		level: 'Advanced Certificate',
		duration: '40 Hours',
		price: 69999,
	},
	{
		code: 'PD-AC03',
		name: 'Proteccio Certified Consent Manager (PCCM)',
		level: 'Advanced Certificate',
		duration: '40 Hours',
		price: 69999,
	},
]

const groups = [
	{
		level: 'Micro Certificate',
		shortLabel: 'Micro',
		badgeClass: 'bg-surface-green-1 text-[#15803D]',
		items: certifications.filter((c) => c.level === 'Micro Certificate'),
	},
	{
		level: 'Professional Certificate',
		shortLabel: 'Professional',
		badgeClass: 'bg-surface-blue-1 text-ink-blue-7',
		items: certifications.filter((c) => c.level === 'Professional Certificate'),
	},
	{
		level: 'Advanced Certificate',
		shortLabel: 'Advanced',
		badgeClass: 'bg-surface-amber-1 text-ink-amber-8',
		items: certifications.filter((c) => c.level === 'Advanced Certificate'),
	},
]

const formatPrice = (price: number) =>
	`₹ ${price.toLocaleString('en-IN')}`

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
