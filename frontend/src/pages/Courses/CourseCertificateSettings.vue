<template>
	<div class="">
		<CollapsibleSection :label="__('Automatic certificates')">
			<div class="flex flex-col gap-y-4">
				<BooleanSwitch
					size="sm"
					v-model="doc.override_certificate_settings"
					:label="__('Override global certificate settings')"
					:description="
						__(
							'Off: this course follows the global defaults from Settings → Certificates.'
						)
					"
					@update:modelValue="markDirty()"
				/>

				<template v-if="doc?.override_certificate_settings">
					<div class="border-t -mx-5" />
					<BooleanSwitch
						size="sm"
						v-model="doc.enable_course_certificates"
						:label="__('Course certificates')"
						:description="
							__('Issue when a learner completes every lesson in the course.')
						"
						@update:modelValue="markDirty()"
					/>
					<BooleanSwitch
						size="sm"
						v-model="doc.enable_chapter_certificates"
						:label="__('Chapter certificates')"
						:description="__('Issue when a learner completes every lesson in a chapter.')"
						@update:modelValue="markDirty()"
					/>
					<BooleanSwitch
						size="sm"
						v-model="doc.enable_lesson_certificates"
						:label="__('Lesson certificates')"
						:description="
							__('Issue when a learner completes a lesson, or all units of a lesson.')
						"
						@update:modelValue="markDirty()"
					/>
					<BooleanSwitch
						size="sm"
						v-model="doc.enable_unit_certificates"
						:label="__('Unit certificates')"
						:description="__('Issue when a learner completes a unit within a lesson.')"
						@update:modelValue="markDirty()"
					/>
					<p class="text-p-xs text-ink-gray-5">
						{{
							__(
								'Each level is independent: turning one off leaves progress, completion and grading for the others untouched.'
							)
						}}
					</p>
				</template>
			</div>
		</CollapsibleSection>

		<template v-if="doc?.override_certificate_settings">
			<CollapsibleSection :label="__('Certificate templates')">
				<div class="flex flex-col gap-y-4">
					<div
						v-for="f in templateFields"
						:key="f.field"
						class="flex flex-col gap-y-1"
					>
						<Link
							v-model="doc[f.field]"
							doctype="Print Format"
							:filters="{ doc_type: 'LMS Certificate' }"
							:label="f.label"
							:placeholder="__('Select a template')"
							variant="outline"
							@update:modelValue="markDirty()"
						/>
						<div class="flex justify-end">
							<Button
								size="xs"
								variant="ghost"
								:disabled="previewing === f.level"
								@click="openPreview(f)"
							>
								<template #prefix>
									<span class="lucide-eye size-3.5" />
								</template>
								{{
									previewing === f.level
										? __('Rendering…')
										: __('Preview')
								}}
							</Button>
						</div>
					</div>
					<p class="text-p-xs text-ink-gray-5">
						{{
							__(
								'Anything left blank falls back to the global template for that level. Preview shows this course filled in with a sample learner, and creates nothing.'
							)
						}}
					</p>
				</div>
			</CollapsibleSection>

			<CollapsibleSection :label="__('Certificate branding')">
				<div class="flex flex-col gap-y-4">
					<div
						v-for="f in brandingFields"
						:key="f.field"
						class="flex flex-col gap-y-1.5"
					>
						<label class="block text-p-sm-medium text-ink-gray-7">
							{{ f.label }}
						</label>
						<div class="flex items-center gap-2 flex-wrap">
							<img
								v-if="getBranding(f.field)"
								:src="getBranding(f.field)"
								:alt="f.label"
								class="size-11 rounded border border-outline-gray-2 bg-white object-contain p-0.5"
							/>
							<span v-else class="text-p-xs text-ink-gray-5">
								{{ __('Using the global default') }}
							</span>
							<FileUploader
								:fileTypes="['.jpg,.jpeg,.gif,.png']"
								@success="(file) => setBranding(f.field, file.file_url)"
								@failure="onUploadFailure"
							>
								<template #default="{ openFileSelector, uploading }">
									<Button
										size="sm"
										variant="outline"
										:loading="uploading"
										@click="openFileSelector"
									>
										<template #prefix>
											<span class="lucide-upload size-4" />
										</template>
										{{ uploading ? __('Uploading') : __('Upload') }}
									</Button>
								</template>
							</FileUploader>
							<Button
								v-if="getBranding(f.field)"
								size="sm"
								variant="ghost"
								theme="red"
								@click="setBranding(f.field, '')"
							>
								<template #prefix>
									<span class="lucide-trash-2 size-4" />
								</template>
								{{ __('Remove') }}
							</Button>
						</div>
					</div>
					<p class="text-p-xs text-ink-gray-5">
						{{ __('Anything left blank falls back to the global asset.') }}
					</p>
				</div>
			</CollapsibleSection>
		</template>
	</div>

	<Dialog
		v-model:open="showPreview"
		:title="previewTitle"
		size="4xl"
	>
		<template #default>
			<div
				v-if="previewHtml"
				ref="previewFrame"
				:title="previewTitle"
				class="certificate-preview-frame relative w-full overflow-hidden rounded border border-outline-gray-2 bg-white"
				:style="{ height: `${previewScale * previewPageHeight}px` }"
			>
				<!--
					sandbox is set to allow-same-origin only, never allow-scripts: the
					document must load its /private/files branding images, which needs
					the session cookie, but must not be able to execute anything. A
					Print Format is authored by a privileged user and the preview data
					is a synthetic learner, so this is a fidelity feature, not a trust
					decision.

					The server renders the certificate onto a 297mm x 210mm page and CSS
					defines 1mm as 96/25.4px, so that is 1122 x 794px, which is what the
					page box assumes. The iframe is then scaled to fit the dialog, so
					the preview keeps the proportions the issued PDF has.
				-->
				<iframe
					:title="previewTitle"
					:srcdoc="previewHtml"
					sandbox="allow-same-origin"
					class="absolute left-0 top-0 origin-top-left border-0"
					:style="{
						width: `${A4_WIDTH_PX}px`,
						height: `${A4_HEIGHT_PX}px`,
						transform: `scale(${previewScale})`,
					}"
					@load="measurePreview"
				/>
			</div>
			<p v-if="previewOverflowsPage" class="mt-2 text-p-xs text-ink-gray-5">
				{{
					__(
						'This template is taller than one A4 landscape page, so the issued PDF will span more than one page. The preview shows all of it.'
					)
				}}
			</p>
			<div
				v-else-if="!previewHtml"
				class="py-16 text-center text-p-sm text-ink-gray-5"
			>
				{{ previewMessage || __('Rendering the certificate…') }}
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { Button, Dialog, FileUploader, call, toast } from 'frappe-ui'
import { computed, inject, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import BooleanSwitch from '@/components/Controls/BooleanSwitch.vue'
import CollapsibleSection from '@/components/CollapsibleSection.vue'
import Link from '@/components/Controls/Link.vue'
import type { CourseFormContext } from '@/types'

const { resource, markDirty } = inject<CourseFormContext>('courseForm')!

const doc = computed(() => resource.doc)

type TemplateField =
	| 'course_certificate_template'
	| 'chapter_certificate_template'
	| 'lesson_certificate_template'
	| 'unit_certificate_template'

const templateFields: {
	field: TemplateField
	level: string
	label: string
}[] = [
	{ field: 'course_certificate_template', level: 'Course', label: __('Course template') },
	{
		field: 'chapter_certificate_template',
		level: 'Chapter',
		label: __('Chapter template'),
	},
	{
		field: 'lesson_certificate_template',
		level: 'Lesson',
		label: __('Lesson template'),
	},
	{ field: 'unit_certificate_template', level: 'Unit', label: __('Unit template') },
]

type BrandingField =
	| 'certificate_logo'
	| 'certificate_signature'
	| 'certificate_stamp'

const brandingFields: { field: BrandingField; label: string }[] = [
	{ field: 'certificate_logo', label: __('Logo') },
	{ field: 'certificate_signature', label: __('Signature') },
	{ field: 'certificate_stamp', label: __('Stamp') },
]

function getBranding(field: BrandingField): string {
	return (doc.value?.[field] as string) || ''
}

function setBranding(field: BrandingField, url: string) {
	if (!doc.value) return
	;(doc.value as Record<string, unknown>)[field] = url
	markDirty()
}

const showPreview = ref<boolean>(false)
const previewing = ref<string | null>(null)
const previewHtml = ref<string>('')
const previewMessage = ref<string>('')
const previewTitle = ref<string>('')

// A4 landscape expressed in CSS pixels. The server renders the certificate onto
// a 297mm x 210mm page and CSS defines 1mm as 96/25.4px, so the preview only
// has to scale that page down to the dialog width.
const MM_TO_PX = 96 / 25.4
const A4_WIDTH_PX = Math.round(297 * MM_TO_PX)
const A4_HEIGHT_PX = Math.round(210 * MM_TO_PX)

const previewFrame = ref<HTMLElement | null>(null)
const previewScale = ref<number>(1)
const previewPageHeight = ref<number>(A4_HEIGHT_PX)
const previewOverflowsPage = ref<boolean>(false)
let previewResizeObserver: ResizeObserver | null = null

function fitPreview() {
	const element = previewFrame.value
	if (!element) return
	// `clientWidth` excludes the 1px border, so the scale is exact rather than
	// 0.5px over, which would introduce a sliver of horizontal scroll.
	const available = element.clientWidth
	previewScale.value = available > 0 ? Math.min(available / A4_WIDTH_PX, 1) : 1
}

/** Grow the frame to whatever the template actually rendered.
 *
 * A4 landscape is the page size the PDF is generated at, but a template is free
 * to lay out taller than that. Clipping the overflow would hide the signature
 * and verification block, so the frame follows the content instead and says so.
 */
function measurePreview(event: Event) {
	const frame = event.target as HTMLIFrameElement | null
	try {
		const doc = frame?.contentDocument
		const rendered = doc?.documentElement?.scrollHeight ?? 0
		if (rendered > 0) {
			previewPageHeight.value = Math.max(A4_HEIGHT_PX, rendered)
			previewOverflowsPage.value = rendered > A4_HEIGHT_PX + 1
		}
	} catch {
		// A cross-origin frame cannot be measured; the A4 default already fits.
	}
}

function stopFittingPreview() {
	previewResizeObserver?.disconnect()
	previewResizeObserver = null
}

watch([showPreview, previewHtml], async ([open, html]) => {
	stopFittingPreview()
	if (!open || !html) return
	// The dialog animates in, so the measured width on the first tick is not
	// final. Wait for layout, measure, then keep tracking so a window resize
	// re-fits instead of leaving a clipped certificate.
	await nextTick()
	fitPreview()
	previewResizeObserver = new ResizeObserver(fitPreview)
	if (previewFrame.value) previewResizeObserver.observe(previewFrame.value)
})

onBeforeUnmount(stopFittingPreview)

async function openPreview(f: { field: TemplateField; level: string }) {
	const course = resource.doc?.name
	if (!course) return
	previewing.value = f.level
	previewHtml.value = ''
	previewMessage.value = ''
	previewPageHeight.value = A4_HEIGHT_PX
	previewOverflowsPage.value = false
	previewTitle.value = `${__('Preview')}: ${course} — ${f.level}`
	showPreview.value = true
	try {
		// The chosen-but-unsaved template is sent so the preview reflects the
		// pending selection; a blank value lets the backend resolve the effective
		// template for that level exactly as issuance would.
		const res = await call('lms.lms.api.preview_certificate_template', {
			course,
			certificate_type: f.level,
			template: (doc.value?.[f.field] as string) || null,
		})
		previewHtml.value = res.html || ''
		if (!previewHtml.value) {
			previewMessage.value = __('The template produced no output.')
		}
	} catch (error: any) {
		let message = __('Could not render the certificate preview.')
		if (error?._server_messages) {
			try {
				message = JSON.parse(JSON.parse(error._server_messages)[0]).message
			} catch {
				/* keep the generic message */
			}
		}
		previewMessage.value = message
	} finally {
		previewing.value = null
	}
}

function onUploadFailure(error: any) {
	let message = __('Error uploading file')
	if (error?._server_messages) {
		try {
			message = JSON.parse(JSON.parse(error._server_messages)[0]).message
		} catch {
			/* fall through to the generic message */
		}
	}
	toast.error(message)
}
</script>
