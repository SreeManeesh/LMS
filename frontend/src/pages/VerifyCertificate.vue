<template>
	<div class="w-full px-5 pt-10 pb-16 sm:px-8 lg:px-10">
		<div class="mx-auto w-full max-w-2xl">
			<h1 class="text-2xl font-bold leading-tight text-ink-gray-9">
				{{ __('Certificate Verification') }}
			</h1>
			<p class="mt-2 text-[15px] leading-6 text-ink-gray-6">
				{{ __('Check whether a certificate is authentic and still valid.') }}
			</p>

			<LoadingIndicator v-if="loading" class="mt-10" />

			<div
				v-else-if="!certificate?.found"
				class="mt-10 rounded-xl border border-outline-red-1 bg-surface-red-1 px-5 py-6"
			>
				<h2 class="text-lg font-semibold text-ink-gray-9">
					{{ __('Certificate not found') }}
				</h2>
				<p class="mt-1 text-sm text-ink-gray-7">
					{{
						__(
							'No certificate matches this ID. Please check the ID and try again.'
						)
					}}
				</p>
			</div>

			<div
				v-else
				class="mt-10 rounded-xl border border-outline-gray-2 bg-surface-base p-6 shadow-sm"
			>
				<div class="flex items-start justify-between gap-4">
					<div>
						<div class="font-mono text-xs text-ink-gray-5">
							{{ certificate.certificate_id }}
						</div>
						<h2 class="mt-1 text-xl font-semibold text-ink-gray-9">
							{{ titleFor(certificate) }}
						</h2>
					</div>
					<span
						class="shrink-0 rounded-full px-3 py-1 text-xs font-medium"
						:class="
							certificate.status === 'Revoked'
								? 'bg-surface-red-1 text-ink-red-1'
								: 'bg-surface-green-1 text-ink-green-1'
						"
					>
						{{ certificate.status === 'Revoked' ? __('Revoked') : __('Valid') }}
					</span>
				</div>

				<dl class="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
					<div v-for="row in detailRows" :key="row.label">
						<dt class="text-xs uppercase tracking-wide text-ink-gray-5">
							{{ row.label }}
						</dt>
						<dd class="mt-1 text-sm text-ink-gray-8">{{ row.value || '—' }}</dd>
					</div>
				</dl>

				<p class="mt-6 border-t border-outline-gray-2 pt-4 text-xs text-ink-gray-5">
					{{
						__(
							'This page confirms the certificate record only. Personal details of the holder are not shown.'
						)
					}}
				</p>
			</div>
		</div>
	</div>
</template>

<script setup>
import { LoadingIndicator, call, usePageMeta } from 'frappe-ui'
import { computed, inject, ref, watch } from 'vue'
import { sessionStore } from '@/stores/session'

const props = defineProps({
	certificateId: {
		type: String,
		required: true,
	},
})

const { brand } = sessionStore()
const dayjs = inject('$dayjs')

usePageMeta(() => ({
	title: __('Certificate Verification'),
	icon: brand.favicon,
}))

const certificate = ref(null)
const loading = ref(true)

const formatDate = (date) => (date ? dayjs(date).format('DD MMM YYYY') : '')

const titleFor = (row) =>
	row.lesson_title || row.chapter_title || row.course_title || row.certificate_id

const detailRows = computed(() => {
	if (!certificate.value) return []
	return [
		{ label: __('Type'), value: __(certificate.value.certificate_type || 'Course') },
		{ label: __('Issued on'), value: formatDate(certificate.value.issue_date) },
		{ label: __('Expires on'), value: formatDate(certificate.value.expiry_date) },
		{ label: __('Issued by'), value: certificate.value.organization },
	]
})

async function fetchCertificate() {
	loading.value = true
	try {
		certificate.value = await call('lms.lms.api.verify_certificate', {
			certificate_id: props.certificateId,
		})
	} catch (error) {
		certificate.value = { found: false }
	} finally {
		loading.value = false
	}
}

// Watched rather than only onMounted: this route keeps the same component
// instance when the viewer checks a second certificate from the same page.
watch(() => props.certificateId, fetchCertificate, { immediate: true })
</script>
