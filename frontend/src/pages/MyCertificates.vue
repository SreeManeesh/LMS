<template>
	<div class="w-full px-5 pt-4 pb-14 sm:px-8 lg:px-10">
		<div class="mx-auto w-full max-w-5xl">
			<header class="flex flex-wrap items-end justify-between gap-3">
				<div>
					<h1 class="text-3xl font-bold leading-tight text-ink-gray-9">
						{{ __('My Certificates') }}
					</h1>
					<p class="mt-2 text-[15px] leading-6 text-ink-gray-6">
						{{
							__(
								'Certificates are issued automatically when you finish a lesson, unit, chapter or course.'
							)
						}}
					</p>
				</div>
				<Button variant="outline" :loading="certificates.loading" @click="reload">
					{{ __('Refresh') }}
				</Button>
			</header>

			<LoadingIndicator v-if="certificates.loading && !certificates.data" class="mt-10" />

			<div v-else-if="certificates.error" class="mt-10 rounded-lg border border-outline-red-1 bg-surface-red-1 px-4 py-3 text-sm text-ink-gray-8">
				{{ certificates.error.messages?.[0] || __('Could not load your certificates.') }}
			</div>

			<div v-else-if="!certificates.data?.length" class="mt-10 grid place-items-center rounded-xl border border-dashed border-outline-gray-3 bg-surface-base px-6 py-16 text-center">
				<span class="lucide-award size-10 text-ink-gray-4" />
				<h2 class="mt-4 text-lg font-semibold text-ink-gray-9">
					{{ __('No certificates yet') }}
				</h2>
				<p class="mt-2 max-w-md text-[15px] leading-6 text-ink-gray-6">
					{{
						__(
							'Finish a lesson, unit, chapter or a whole course and your certificate will appear here automatically.'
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

			<ul v-else class="mt-8 grid gap-4 sm:grid-cols-2">
				<li
					v-for="certificate in certificates.data"
					:key="certificate.certificate_id"
					class="flex flex-col rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm"
				>
					<div class="flex items-start justify-between gap-3">
						<div class="min-w-0">
							<div class="font-mono text-xs text-ink-gray-5">
								{{ certificate.certificate_id }}
							</div>
							<h3 class="mt-1 truncate text-base font-semibold text-ink-gray-9">
								{{ titleFor(certificate) }}
							</h3>
						</div>
						<span
							class="shrink-0 rounded-full px-2.5 py-1 text-xs font-medium"
							:class="
								certificate.status === 'Revoked'
									? 'bg-surface-red-1 text-ink-red-1'
									: 'bg-surface-green-1 text-ink-green-1'
							"
						>
							{{ certificate.status || __('Valid') }}
						</span>
					</div>

					<div class="mt-3 flex flex-wrap items-center gap-2 text-xs text-ink-gray-6">
						<span class="rounded bg-surface-gray-2 px-2 py-0.5 font-medium text-ink-gray-7">
							{{ __(certificate.certificate_type || 'Course') }}
						</span>
						<span v-if="certificate.issue_date">
							{{ __('Issued on') }} {{ formatDate(certificate.issue_date) }}
						</span>
						<span v-if="certificate.expiry_date">
							{{ __('Expires') }} {{ formatDate(certificate.expiry_date) }}
						</span>
					</div>

					<div class="mt-4 flex flex-wrap items-center gap-2 pt-1">
						<Button
							v-if="certificate.status !== 'Revoked'"
							size="sm"
							variant="solid"
							:loading="downloading === certificate.certificate_id"
							@click="download(certificate)"
						>
							{{ __('Download PDF') }}
						</Button>
						<Button
							size="sm"
							variant="outline"
							@click="openVerification(certificate)"
						>
							{{ __('Verify') }}
						</Button>
					</div>
				</li>
			</ul>
		</div>
	</div>
</template>

<script setup>
import {
	Button,
	LoadingIndicator,
	call,
	createResource,
	toast,
	usePageMeta,
} from 'frappe-ui'
import { inject, ref } from 'vue'
import { sessionStore } from '@/stores/session'

const { brand } = sessionStore()
const dayjs = inject('$dayjs')

usePageMeta(() => ({
	title: __('My Certificates'),
	icon: brand.favicon,
}))

const certificates = createResource({
	url: 'lms.lms.api.get_my_certificates',
	auto: true,
})

const downloading = ref(null)

const formatDate = (date) => (date ? dayjs(date).format('DD MMM YYYY') : '')

const titleFor = (certificate) =>
	certificate.lesson_title ||
	certificate.chapter_title ||
	certificate.course_title ||
	certificate.batch_title ||
	certificate.certificate_id

function reload() {
	certificates.reload()
}

function openVerification(certificate) {
	window.open(certificate.verification_url, '_blank', 'noopener')
}

async function download(certificate) {
	downloading.value = certificate.certificate_id
	try {
		const { url } = await call('lms.lms.api.get_certificate_pdf_url', {
			certificate_id: certificate.certificate_id,
		})
		window.open(url, '_blank', 'noopener')
	} catch (error) {
		toast.error(error.messages?.[0] || __('Could not download the certificate.'))
	} finally {
		downloading.value = null
	}
}
</script>
