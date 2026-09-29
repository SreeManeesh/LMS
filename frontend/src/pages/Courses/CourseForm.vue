<template>
	<SkeletonLoader
		v-if="!courseResource.doc"
		variant="form"
		class="flex-1 min-h-0"
	/>
	<!-- Below `md` the two panes stack, so neither may keep its own scroll box:
	     the aside's settings have to continue the same scroll the details
	     started. Everything responsive here hangs off `md`, the width at which
	     the columns actually split — a narrower cutoff would leave a band where
	     the panes are stacked but still scroll independently. -->
	<div v-else class="grid grid-cols-1 flex-1 lg:min-h-0 lg:grid-cols-[1fr_340px] xl:grid-cols-[1fr_380px] divide-y lg:divide-y-0 lg:divide-x divide-slate-200">
		<div class="space-y-6 p-6 sm:p-8 max-w-4xl lg:overflow-y-auto">
			<CourseDetailsSection />
			<CourseOverviewSection />
		</div>
		<aside
			class="bg-slate-50/50 p-5 sm:p-6 lg:overflow-y-auto space-y-5"
		>
			<div class="flex items-center gap-2 pb-3 border-b border-slate-200">
				<span class="lucide-sliders size-4 text-[#123B75]" />
				<span class="text-xs font-bold uppercase tracking-wider text-slate-700">
					{{ __('Publishing & Access') }}
				</span>
			</div>
			<CoursePublishSettings />

			<div class="flex items-center gap-2 pt-2 pb-3 border-b border-slate-200">
				<span class="lucide-award size-4 text-[#123B75]" />
				<span class="text-xs font-bold uppercase tracking-wider text-slate-700">
					{{ __('Certificates') }}
				</span>
			</div>
			<CourseCertificateSettings />
		</aside>
	</div>
</template>

<script setup lang="ts">
import { createResource, createDocumentResource, toast } from 'frappe-ui'
import {
	computed,
	getCurrentInstance,
	inject,
	nextTick,
	onMounted,
	provide,
	reactive,
	ref,
	watch,
} from 'vue'
import { useRouter } from 'vue-router'
import { getMetaInfo, updateMetaInfo } from '@/utils'
import { validateCourse } from '@/utils/courseForm'
import {
	useKeyboardShortcuts,
	saveShortcut,
} from '@/composables/useKeyboardShortcuts'
import { exportCourseAsZip } from '@/utils/exportCourse'
import SkeletonLoader from '@/components/SkeletonLoader.vue'
import CourseDetailsSection from '@/pages/Courses/CourseDetailsSection.vue'
import CourseOverviewSection from '@/pages/Courses/CourseOverviewSection.vue'
import CoursePublishSettings from '@/pages/Courses/CoursePublishSettings.vue'
import CourseCertificateSettings from '@/pages/Courses/CourseCertificateSettings.vue'
import type { LMSCourse } from '@/types/lms/LMSCourse'
import type { CourseInstructor } from '@/types/lms/CourseInstructor'
import type { RelatedCourses as RelatedCoursesRow } from '@/types/lms/RelatedCourses'
import type {
	CourseDetails,
	CourseFormContext,
	CourseFormMeta,
	Resource,
	SessionUser,
} from '@/types'

interface DialogAction {
	label: string
	theme?: string
	variant?: string
	onClick: (close: () => void) => void
}
type DialogFn = (opts: {
	title: string
	message: string
	actions: DialogAction[]
}) => void

interface CourseMenuItem {
	label: string
	icon: string
	theme?: string
	onClick: () => void
}

const props = defineProps<{
	course: Resource<CourseDetails | null>
}>()

const user = inject<SessionUser>('$user')!
const router = useRouter()
const app = getCurrentInstance()!
const { $dialog } = app.appContext.config.globalProperties as {
	$dialog: DialogFn
}

const isDirty = ref<boolean>(false)
const instructors = ref<string[]>([])
const related_courses = ref<string[]>([])
const meta = reactive<CourseFormMeta>({ description: '', keywords: '' })

const courseResource = createDocumentResource({
	doctype: 'LMS Course',
	name: props.course.data?.name,
	auto: true,
}) as Resource<LMSCourse | null>

// Set while the form is being populated from a server fetch so the resulting
// field updates don't arm the dirty flag (mirrors the lesson editor's load guard).
let applyingServerData = false

const validateForm = (): string | null =>
	validateCourse({
		doc: courseResource.doc ?? null,
		instructors: instructors.value,
	})

// Edits only arm the "Not Saved" badge; nothing is persisted until the user
// presses Save (or Cmd/Ctrl+S).
const markDirty = (): void => {
	if (applyingServerData) return
	isDirty.value = true
}

const courseFormContext: CourseFormContext = {
	resource: courseResource,
	instructors,
	relatedCourses: related_courses,
	meta,
	markDirty,
}
provide<CourseFormContext>('courseForm', courseFormContext)

onMounted(() => {
	if (!user.data?.is_moderator && !user.data?.is_instructor) {
		router.push({ name: 'Courses' })
	}
})

useKeyboardShortcuts({ shortcuts: [saveShortcut(() => submitCourse())] })

watch(
	() => courseResource.doc,
	() => {
		// A failed/empty fetch still fires this watch; the body assumes a
		// loaded doc.
		if (!courseResource.doc) return
		applyingServerData = true
		getMetaInfo('courses', courseResource.doc?.name, meta)
		updateCourseData()
		checkPermission()
		nextTick(() => {
			applyingServerData = false
		})
	}
)

const updateCourseData = (): void => {
	const doc = courseResource.doc
	if (!doc) return
	Object.keys(doc).forEach((key) => {
		if (key === 'instructors') {
			instructors.value = []
			doc.instructors?.forEach((i: CourseInstructor) => {
				if (i.instructor) instructors.value.push(i.instructor)
			})
		} else if (key === 'related_courses') {
			related_courses.value = []
			doc.related_courses?.forEach((c: RelatedCoursesRow) => {
				if (c.course) related_courses.value.push(c.course)
			})
		}
	})
	const checkboxes: (keyof LMSCourse)[] = [
		'published',
		'upcoming',
		'disable_self_learning',
		'paid_course',
		'featured',
		'enable_certification',
		'paid_certificate',
	]
	for (const key of checkboxes) {
		;(doc as Record<string, unknown>)[key] = doc[key] ? true : false
	}
}

const submitCourse = (): void => {
	const error = validateForm()
	if (error) {
		toast.error(error)
		return
	}
	updateCourse()
}

const updateCourse = (): void => {
	// Drop `modified` from the payload: this form does an intentional whole-doc
	// last-write-wins save, and sending a stale `modified` trips Frappe's
	// timestamp guard when the course was touched elsewhere (publish toggle,
	// lesson-editor save) since the form loaded.
	const docFields: Record<string, unknown> = { ...courseResource.doc }
	delete docFields.modified
	courseResource.setValue.submit(
		{
			...docFields,
			instructors: instructors.value.map((i) => ({ instructor: i })),
			related_courses: related_courses.value.map((c) => ({ course: c })),
		},
		{
			onSuccess() {
				updateMetaInfo('courses', courseResource.doc?.name, meta)
				toast.success(__('Course updated successfully'))
				isDirty.value = false
				courseResource.reload()
				// Refresh the shared course resource so sibling tabs (Overview,
				// Dashboard) reflect the saved changes without a page reload.
				props.course.reload()
			},
			onError(err: { messages?: string[] } | string) {
				// The orange "unsaved" badge remains (isDirty is untouched) so
				// the change isn't silently lost.
				toast.error(
					typeof err === 'string' ? err : err.messages?.[0] ?? 'Error'
				)
				console.error(err)
			},
		}
	)
}

const deleteCourse = createResource({
	url: 'lms.lms.api.delete_course',
	makeParams() {
		return { course: courseResource.doc?.name }
	},
	onSuccess() {
		toast.success(__('Course deleted successfully'))
		// Land on the creator's "Created" courses — pick another course to edit.
		router.push({ name: 'Courses', query: { tab: 'created' } })
	},
	onError(err: { messages?: string[] } | string) {
		toast.error(
			typeof err === 'string' ? err : err.messages?.[0] ?? __('Error')
		)
	},
}) as Resource<unknown>

const trashCourse = (): void => {
	$dialog({
		title: __('Delete Course'),
		message: __(
			'Deleting the course will also delete all its chapters and lessons. Are you sure you want to delete this course?'
		),
		actions: [
			{
				label: __('Delete'),
				theme: 'red',
				variant: 'solid',
				onClick(close) {
					deleteCourse.submit()
					close()
				},
			},
		],
	})
}

const courseMenu = computed<CourseMenuItem[]>(() => [
	{
		label: __('Export'),
		icon: 'lucide-download',
		onClick: () => exportCourseAsZip(courseResource.doc?.name),
	},
	{
		label: __('Delete'),
		icon: 'lucide-trash-2',
		theme: 'red',
		onClick: () => trashCourse(),
	},
])

const checkPermission = (): void => {
	if (user.data?.is_moderator) return
	const isInstructor = instructors.value?.some(
		(i: string) => i == user.data?.name
	)
	if (!isInstructor) router.push({ name: 'Courses' })
}

defineExpose({ isDirty, submitCourse, trashCourse, courseMenu })
</script>
