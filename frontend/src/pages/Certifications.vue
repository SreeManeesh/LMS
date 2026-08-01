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

			<!-- Admin: certificate generator -->
			<div v-if="isAdmin" class="mt-6">
				<header class="flex flex-wrap items-end justify-between gap-3">
					<div>
						<h1 class="text-3xl font-bold leading-tight text-ink-gray-9">
							{{ __('Certificate Generator') }}
						</h1>
						<p class="mt-2 max-w-xl text-[15px] leading-6 text-ink-gray-6">
							{{
								__(
									'Design a certificate — pick the course, logo, colors, recipient and certifying person, then download it as a PDF.'
								)
							}}
						</p>
					</div>
				</header>

				<div class="mt-8 grid gap-6 lg:grid-cols-[360px,1fr]">
					<!-- controls -->
					<div
						class="h-fit space-y-4 rounded-xl border border-outline-gray-2 bg-surface-base p-5 shadow-sm"
					>
						<Link v-model="form.course" doctype="LMS Course" :label="__('Course')" />

						<FormControl
							v-model="form.member_name"
							:label="__('Recipient Name')"
							:required="true"
						/>
						<FormControl
							v-model="form.issue_date"
							type="date"
							:label="__('Issue Date')"
						/>

						<div>
							<div class="mb-1.5 text-p-sm-medium text-ink-gray-7">
								{{ __('Company Logo') }}
							</div>
							<FileUploader
								:fileTypes="['image/*']"
								@success="onLogoSuccess"
								@failure="onUploadFailure"
							>
								<template #default="{ uploading, progress, openFileSelector }">
									<div class="flex items-center gap-3">
										<div
											class="grid h-16 w-24 shrink-0 place-items-center overflow-hidden rounded-md border border-outline-gray-2 bg-surface-gray-2"
										>
											<img
												v-if="form.logo"
												:src="form.logo"
												alt=""
												class="size-full object-contain"
											/>
											<span v-else class="lucide-image size-5 text-ink-gray-4" />
										</div>
										<Button
											variant="outline"
											:loading="uploading"
											@click="openFileSelector"
										>
											{{
												uploading
													? `${__('Uploading')} ${progress}%`
													: form.logo
														? __('Replace')
														: __('Upload')
											}}
										</Button>
										<Button
											v-if="form.logo && !uploading"
											variant="ghost"
											theme="red"
											@click="form.logo = ''"
										>
											{{ __('Remove') }}
										</Button>
									</div>
								</template>
							</FileUploader>
						</div>

						<div>
							<div class="mb-1.5 text-p-sm-medium text-ink-gray-7">
								{{ __('Company Stamp') }}
							</div>
							<FileUploader
								:fileTypes="['image/*']"
								@success="onCompanyStampSuccess"
								@failure="onUploadFailure"
							>
								<template #default="{ uploading, progress, openFileSelector }">
									<div class="flex items-center gap-3">
										<div
											class="grid h-16 w-24 shrink-0 place-items-center overflow-hidden rounded-md border border-outline-gray-2 bg-surface-gray-2"
										>
											<img
												v-if="form.company_stamp"
												:src="form.company_stamp"
												alt=""
												class="size-full object-contain"
											/>
											<span v-else class="lucide-image size-5 text-ink-gray-4" />
										</div>
										<Button
											variant="outline"
											:loading="uploading"
											@click="openFileSelector"
										>
											{{
												uploading
													? `${__('Uploading')} ${progress}%`
													: form.company_stamp
														? __('Replace')
														: __('Upload')
											}}
										</Button>
										<Button
											v-if="form.company_stamp && !uploading"
											variant="ghost"
											theme="red"
											@click="form.company_stamp = ''"
										>
											{{ __('Remove') }}
										</Button>
									</div>
								</template>
							</FileUploader>
						</div>

						<FormControl
							v-model="form.company_stamp_name"
							:label="__('Company Stamp Name')"
						/>

						<div class="grid grid-cols-3 gap-3">
							<div v-for="pick in colorPicks" :key="pick.key">
								<label
									:for="`cert-${pick.key}`"
									class="mb-1.5 block text-p-sm-medium text-ink-gray-7"
								>
									{{ __(pick.label) }}
								</label>
								<input
									:id="`cert-${pick.key}`"
									type="color"
									:value="form[pick.key]"
									@input="form[pick.key] = ($event.target as HTMLInputElement).value"
									class="h-9 w-full cursor-pointer rounded-md border border-outline-gray-2 bg-transparent p-1"
								/>
							</div>
						</div>
						<div
							class="flex items-center justify-between gap-2 text-xs text-ink-gray-5"
						>
							<span class="font-mono"
								>{{ form.border_color }} · {{ form.accent_color }} ·
								{{ form.text_color }}</span
							>
							<Button variant="ghost" size="sm" @click="resetColors">
								{{ __('Reset') }}
							</Button>
						</div>

						<FormControl
							v-model="form.signatory_name"
							:label="__('Certifying Person Name')"
						/>
						<FormControl
							v-model="form.signatory_designation"
							:label="__('Designation')"
						/>

						<Button
							variant="solid"
							class="w-full"
							:loading="generating"
							:disabled="!canGenerate"
							@click="generateCertificate"
						>
							<template #prefix>
								<span class="lucide-download size-4" />
							</template>
							{{ __('Generate & Download PDF') }}
						</Button>
					</div>

					<!-- live preview -->
					<div class="min-w-0">
						<h2 class="text-[15px] font-semibold text-ink-gray-9">
							{{ __('Live Preview') }}
						</h2>
						<div
							ref="previewWrap"
							class="mt-3 overflow-hidden rounded-xl border border-outline-gray-2 bg-white shadow-sm"
							:style="{ height: previewHeight + 'px' }"
						>
							<div :style="previewScaleStyle">
								<iframe
									:title="__('Certificate preview')"
									:srcdoc="previewHtml"
									class="block border-0"
									:style="{
										width: PREVIEW_W + 'px',
										height: PREVIEW_H + 'px',
										background: '#fff',
									}"
								/>
							</div>
						</div>
						<p class="mt-2 text-xs text-ink-gray-5">
							{{ __('Preview is scaled to fit — the PDF is full A4 landscape.') }}
						</p>
					</div>
				</div>
			</div>

			<!-- Student view -->
			<div v-else class="mt-6">
				<h1 class="text-3xl font-bold leading-tight text-ink-gray-9">
					{{ __('Certifications') }}
				</h1>
				<p class="mt-2 text-[15px] leading-6 text-ink-gray-6">
					{{
						__('Professional certifications in data privacy and compliance')
					}}
				</p>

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
	</div>
</template>
<script setup lang="ts">
import { BadgeCheck } from 'lucide-vue-next'
import { usePageMeta } from 'frappe-ui'
import { sessionStore } from '@/stores/session'
import BackButton from '@/components/BackButton.vue'
import Link from '@/components/Controls/Link.vue'
import { onMounted, computed, ref, watch, inject } from 'vue'
import { Button, FileUploader, FormControl, createResource, toast, call } from 'frappe-ui'

const { brand } = sessionStore()

usePageMeta(() => {
	return {
		title: __('Certifications'),
		icon: brand.favicon,
	}
})

const PREVIEW_W = 1200
const PREVIEW_H = 849

const DEFAULTS = {
	border_color: '#14532D',
	accent_color: '#D4AF37',
	text_color: '#111827',
}

const form = ref<{
	course: string
	member_name: string
	issue_date: string
	logo: string
	company_stamp: string
	company_stamp_name: string
	border_color: string
	accent_color: string
	text_color: string
	signatory_name: string
	signatory_designation: string
}>({
	course: '',
	member_name: '',
	issue_date: '',
	logo: '',
	company_stamp: '',
	company_stamp_name: '',
	...DEFAULTS,
	signatory_name: '',
	signatory_designation: '',
})

const colorPicks = [
	{ key: 'border_color', label: 'Border Color' },
	{ key: 'accent_color', label: 'Accent Color' },
	{ key: 'text_color', label: 'Text Color' },
]

function resetColors(): void {
	form.value.border_color = DEFAULTS.border_color
	form.value.accent_color = DEFAULTS.accent_color
	form.value.text_color = DEFAULTS.text_color
}

function onLogoSuccess(file: { file_url: string }): void {
	form.value.logo = file.file_url
}

function onCompanyStampSuccess(file: { file_url: string }): void {
	form.value.company_stamp = file.file_url
}

function onUploadFailure(): void {
	toast.error(__('Could not upload the logo'))
}

const user = inject<any>('$user')
const isAdmin = computed<boolean>(
	() =>
		Boolean(user?.data?.is_moderator) ||
		Boolean(user?.data?.is_instructor) ||
		Boolean(user?.data?.is_evaluator)
)

const canGenerate = computed<boolean>(
	() => Boolean(form.value.member_name.trim()) && Boolean(form.value.course)
)

const courseTitle = ref<string>('')
const courseTitleResource = createResource({
	url: 'frappe.client.get',
	onSuccess: (doc: { title?: string }) => {
		courseTitle.value = doc?.title || form.value.course
	},
})
watch(
	() => form.value.course,
	(v: string) => {
		courseTitle.value = v
		if (!v) return
		courseTitleResource.update({
			params: { doctype: 'LMS Course', name: v, fields: ['title'] },
		})
		courseTitleResource.reload()
	}
)

const esc = (s: string | null | undefined): string =>
	String(s ?? '')
		.replace(/&/g, '&amp;')
		.replace(/</g, '&lt;')
		.replace(/>/g, '&gt;')
		.replace(/"/g, '&quot;')

const PREVIEW_CSS = `
	html, body { margin: 0; padding: 0; }
	* { box-sizing: border-box; }
	body { font-family: Georgia, 'Times New Roman', serif; background: #ffffff; }
	.certificate { width: 297mm; height: 210mm; padding: 5mm; margin: 0; }
	.certificate .inner { width: 100%; height: 100%; border: 1.2px solid ${'$'}{border}; padding: 18mm 20mm; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }
	.logo { max-height: 26mm; max-width: 90mm; margin-bottom: 7mm; object-fit: contain; }
	.logo-placeholder { color: ${'$'}{text}; opacity: 0.35; font-size: 14pt; margin-bottom: 7mm; letter-spacing: 2mm; text-transform: uppercase; }
	.eyebrow { font-size: 11pt; letter-spacing: 5mm; text-transform: uppercase; color: ${'$'}{accent}; margin-bottom: 4mm; font-weight: bold; }
	.heading { font-size: 42pt; letter-spacing: 4mm; text-transform: uppercase; color: ${'$'}{accent}; font-weight: bold; margin: 0; }
	.subheading { font-size: 13pt; letter-spacing: 2mm; text-transform: uppercase; color: ${'$'}{text}; margin: 2mm 0 7mm; }
	.intro { font-size: 12.5pt; color: ${'$'}{text}; margin: 0; }
	.name { font-size: 30pt; color: ${'$'}{accent}; font-weight: bold; margin: 4mm 0 2mm; }
	.verified { font-size: 12.5pt; color: ${'$'}{text}; margin: 0; }
	.course { font-size: 19pt; color: ${'$'}{text}; font-weight: bold; margin: 3mm 0; }
	.issued { font-size: 12.5pt; color: ${'$'}{text}; margin: 0 0 10mm; }
	.footer { width: 100%; display: flex; justify-content: space-between; align-items: flex-end; margin-top: auto; }
	.org { font-size: 12pt; color: ${'$'}{text}; text-align: left; line-height: 1.5; }
	.org img { max-height: 64px; max-width: 283px; object-fit: contain; }
	.stamp-name { margin-top: 6px; font-size: 10px; letter-spacing: 1px; }
	.signature { text-align: center; }
	.signature .line { width: 50mm; border-top: 1.2px solid ${'$'}{text}; margin: 0 auto; }
	.signatory { font-size: 14pt; color: ${'$'}{text}; font-weight: bold; margin-top: 2mm; }
	.designation { font-size: 11pt; color: ${'$'}{text}; margin-top: 1mm; }
`

const previewCss = computed<string>(() =>
	PREVIEW_CSS.replace('${border}', form.value.border_color)
		.replace('${accent}', form.value.accent_color)
		.replaceAll('${text}', form.value.text_color)
)

const previewHtml = computed<string>(() => {
	const f = form.value
	const title = courseTitle.value || f.course
	const logo =
		f.logo.trim() === ''
			? `<div class="logo-placeholder">${esc('Your Logo')}</div>`
			: `<img class="logo" src="${esc(f.logo)}" alt="" />`
	const member =
		f.member_name.trim() === ''
			? '<span style="color:#9ca3af">Recipient Name</span>'
			: esc(f.member_name)
	const signatory =
		f.signatory_name.trim() === ''
			? '<span style="color:#9ca3af">Certifying Person</span>'
			: esc(f.signatory_name)
	const designation =
		f.signatory_designation.trim() === ''
			? '<span style="color:#9ca3af">Designation</span>'
			: esc(f.signatory_designation)
	const date =
		f.issue_date === ''
			? '<span style="color:#9ca3af">Date</span>'
			: esc(f.issue_date)
	return `<!DOCTYPE html>
<html>
<head><meta charset="utf-8" /><style>${previewCss.value}</style></head>
<body>
<div class="certificate">
	<div class="inner">
		${logo}
		<div class="eyebrow">Certificate</div>
		<h1 class="heading">Of Completion</h1>
		<div class="subheading">This is to certify that</div>
		<div class="name">${member}</div>
		<div class="verified">has successfully completed the course</div>
		<div class="course">${esc(title)}</div>
		<div class="issued">on ${date}</div>
		<div class="footer">
			<div class="org">
				${f.company_stamp ? `<img src="${esc(f.company_stamp)}" alt="" />` : ''}
				${f.company_stamp_name.trim() ? `<div class="stamp-name">${esc(f.company_stamp_name)}</div>` : ''}
			</div>
			<div class="signature">
				<div class="line"></div>
				<div class="signatory">${signatory}</div>
				<div class="designation">${designation}</div>
			</div>
		</div>
	</div>
</div>
</body>
</html>`
})

const previewWrap = ref<HTMLElement | null>(null)
const previewWidth = ref<number>(1200)
onMounted(() => {
	const el = previewWrap.value
	if (!el) return
	const ro = new ResizeObserver((entries: ResizeObserverEntry[]) => {
		previewWidth.value = entries[0].contentRect.width
	})
	ro.observe(el)
})

const scale = computed<number>(() => {
	if (previewWidth.value <= 0) return 1
	return Math.min(previewWidth.value / PREVIEW_W, 1)
})
const previewHeight = computed<number>(() => Math.round(PREVIEW_H * scale.value))
const previewScaleStyle = computed(() => ({
	transform: `scale(${scale.value})`,
	transformOrigin: 'top left',
}))

const generating = ref<boolean>(false)

function generateCertificate(): void {
	if (!canGenerate.value || generating.value) return
	generating.value = true
	call('lms.lms.api.generate_certificate_pdf', {
		member_name: form.value.member_name.trim(),
		course: form.value.course,
		issue_date: form.value.issue_date,
		logo: form.value.logo || null,
		company_stamp: form.value.company_stamp || null,
		company_stamp_name: form.value.company_stamp_name.trim(),
		border_color: form.value.border_color,
		accent_color: form.value.accent_color,
		text_color: form.value.text_color,
		signatory_name: form.value.signatory_name.trim(),
		signatory_designation: form.value.signatory_designation.trim(),
	})
		.then(({ pdf, certificate_action }: { pdf: string; certificate_action?: string }) => {
			const binary = atob(pdf)
			const bytes = new Uint8Array(binary.length)
			for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)
			const url = URL.createObjectURL(
				new Blob([bytes], { type: 'application/pdf' })
			)
			const a = document.createElement('a')
			const courseSlug = (form.value.course || 'certificate')
				.toLowerCase()
				.replace(/[^a-z0-9]+/g, '-')
			a.href = url
			a.download = `${courseSlug}-certificate.pdf`
			document.body.appendChild(a)
			a.click()
			a.remove()
			URL.revokeObjectURL(url)
			toast.success(
				certificate_action === 'updated'
					? __('Certificate updated and published to Certified Members')
					: __('Certificate generated and published to Certified Members')
			)
		})
		.catch((err: { messages?: string[] }) => {
			toast.error(err.messages?.[0] || __('Could not generate the certificate'))
		})
		.finally(() => {
			generating.value = false
		})
}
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
