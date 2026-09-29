<template>
	<SkeletonLoader v-if="!course.data" variant="course-page" />
	<div v-else class="w-full px-4 sm:px-6 py-4">
		<!-- Course Admin / Instructor View: Integrated Outline, Editor & Settings -->
		<div v-if="isCourseAdmin" class="space-y-6">
			<!-- Admin Sub-Navigation Header -->
			<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200">
				<div class="flex items-center gap-1.5 p-1 bg-slate-100/90 rounded-xl border border-slate-200/80 w-fit">
					<button
						type="button"
						@click="switchSubTab('outline')"
						:class="[
							'flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-sm font-semibold transition-all duration-150',
							activeSubTab === 'outline'
								? 'bg-white text-slate-900 shadow-xs border border-slate-200/70'
								: 'text-slate-600 hover:text-slate-900 hover:bg-slate-200/50'
						]"
					>
						<span class="lucide-layout-list size-4 text-[#123B75]" />
						<span>{{ __('Course Outline') }}</span>
					</button>

					<button
						type="button"
						@click="switchSubTab('editor')"
						:class="[
							'flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-sm font-semibold transition-all duration-150',
							activeSubTab === 'editor'
								? 'bg-white text-slate-900 shadow-xs border border-slate-200/70'
								: 'text-slate-600 hover:text-slate-900 hover:bg-slate-200/50'
						]"
					>
						<span class="lucide-pencil-ruler size-4 text-[#2563EB]" />
						<span>{{ __('Course Editor') }}</span>
						<Badge v-if="courseEditorRef?.isDirty" theme="orange" size="sm">
							{{ __('Not Saved') }}
						</Badge>
					</button>

					<button
						type="button"
						@click="switchSubTab('settings')"
						:class="[
							'flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-sm font-semibold transition-all duration-150',
							activeSubTab === 'settings'
								? 'bg-white text-slate-900 shadow-xs border border-slate-200/70'
								: 'text-slate-600 hover:text-slate-900 hover:bg-slate-200/50'
						]"
					>
						<span class="lucide-settings-2 size-4 text-slate-600" />
						<span>{{ __('Settings') }}</span>
						<Badge v-if="courseFormRef?.isDirty" theme="orange" size="sm">
							{{ __('Not Saved') }}
						</Badge>
					</button>

					<button
						type="button"
						@click="switchSubTab('grading')"
						:class="[
							'flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-sm font-semibold transition-all duration-150',
							activeSubTab === 'grading'
								? 'bg-white text-slate-900 shadow-xs border border-slate-200/70'
								: 'text-slate-600 hover:text-slate-900 hover:bg-slate-200/50'
						]"
					>
						<span class="lucide-graduation-cap size-4 text-[#059669]" />
						<span>{{ __('Grading') }}</span>
						<Badge
							v-if="course.data.grading_enabled"
							theme="green"
							size="sm"
						>
							{{ __('On') }}
						</Badge>
					</button>
				</div>

				<!-- Action Bar for active sub-tab -->
				<div class="flex items-center gap-2">
					<!-- Editor Actions -->
					<template v-if="activeSubTab === 'editor' && editorSelected">
						<Badge v-if="courseEditorRef?.isDirty" theme="orange">
							{{ __('Not Saved') }}
						</Badge>
						<Tooltip v-if="!courseEditorRef?.isDirty" :text="__('No changes to save')">
							<Button variant="solid" :disabled="true" size="sm">
								{{ courseEditorRef?.isUnit ? __('Save Unit') : __('Save Lesson') }}
							</Button>
						</Tooltip>
						<ShortcutTooltip v-else :label="__('Save')" combo="Mod+S">
							<Button
								variant="solid"
								size="sm"
								@click="courseEditorRef?.saveSelectedLesson()"
							>
								{{ courseEditorRef?.isUnit ? __('Save Unit') : __('Save Lesson') }}
							</Button>
						</ShortcutTooltip>
						<Tooltip v-if="courseEditorRef?.lessonHasVideo" :text="__('Video Statistics')">
							<Button
								variant="ghost"
								size="sm"
								@click="courseEditorRef?.openVideoStats()"
							>
								<template #icon>
									<span class="lucide-trending-up size-4" />
								</template>
							</Button>
						</Tooltip>
						<Tooltip :text="__('How to edit a lesson')">
							<Button
								variant="ghost"
								size="sm"
								@click="showLessonHelp = true"
							>
								<template #icon>
									<span class="lucide-info size-4" />
								</template>
							</Button>
						</Tooltip>
						<router-link
							:to="{
								name: 'Lesson',
								params: {
									courseName: course.data.name,
									chapterNumber: editorSelected.chapterNumber,
									lessonNumber: editorSelected.lessonNumber,
								},
								query: { studentView: 1 },
							}"
						>
							<Button variant="outline" size="sm">
								<template #prefix>
									<span class="lucide-eye size-4" />
								</template>
								{{ __('Student View') }}
							</Button>
						</router-link>
					</template>

					<!-- Settings Actions -->
					<template v-else-if="activeSubTab === 'settings' && courseFormRef">
						<Badge v-if="courseFormRef?.isDirty" theme="orange">
							{{ __('Not Saved') }}
						</Badge>
						<Dropdown
							:options="courseOptions"
							:button="{
								icon: 'lucide-ellipsis',
								variant: 'ghost',
								label: __('Course options'),
							}"
							side="bottom"
							align="end"
						/>
						<Tooltip v-if="!courseFormRef?.isDirty" :text="__('No changes to save')">
							<Button variant="solid" :disabled="true" size="sm">
								{{ __('Save Settings') }}
							</Button>
						</Tooltip>
						<ShortcutTooltip v-else :label="__('Save')" combo="Mod+S">
							<Button
								variant="solid"
								size="sm"
								@click="courseFormRef?.submitCourse()"
							>
								{{ __('Save Settings') }}
							</Button>
						</ShortcutTooltip>
						<Button
							v-if="user?.data?.is_moderator"
							:variant="course.data?.published ? 'outline' : 'solid'"
							:theme="course.data?.published ? 'red' : 'gray'"
							:loading="publishToggle.loading"
							size="sm"
							@click="togglePublishCourse"
						>
							{{ course.data?.published ? __('Unpublish') : __('Publish') }}
						</Button>
					</template>

					<!-- Outline Actions -->
					<template v-else-if="activeSubTab === 'outline'">
						<Button
							variant="outline"
							size="sm"
							@click="switchSubTab('editor')"
						>
							<template #prefix>
								<span class="lucide-pencil size-3.5" />
							</template>
							{{ __('Open Editor') }}
						</Button>
						<Button
							variant="outline"
							size="sm"
							@click="switchSubTab('settings')"
						>
							<template #prefix>
								<span class="lucide-settings-2 size-3.5" />
							</template>
							{{ __('Settings') }}
						</Button>
					</template>
				</div>
			</div>

			<!-- Sub-View 1: Studio Outline -->
			<div v-show="activeSubTab === 'outline'" class="space-y-6">
				<section>
					<SkeletonLoader
						v-if="outline.loading && !outline.data"
						variant="list"
						:count="6"
					/>
					<CourseOutline
						v-else
						:courseName="course.data.name"
						:getProgress="course.data.membership ? true : false"
						:editorLinks="isCourseAdmin"
						:allowEdit="true"
					/>
				</section>

				<!-- Course Details, Updates & Reviews Section aligned with 12-col grid -->
				<div class="grid grid-cols-1 lg:grid-cols-12 gap-6 pt-6 border-t border-slate-200">
					<div class="lg:col-span-8 xl:col-span-8 space-y-6">
						<section v-if="course.data.description" class="space-y-3">
							<h2 class="text-xl font-bold text-slate-900">
								{{ __('About this course') }}
							</h2>
							<div
								v-html="sanitizeRichHTML(course.data.description)"
								class="ProseMirror prose prose-sm max-w-none !whitespace-normal prose-table:table-fixed prose-td:p-2 prose-th:p-2 prose-td:border prose-th:border prose-td:border-outline-gray-2 prose-th:border-outline-gray-2 prose-td:relative prose-th:relative prose-th:bg-surface-gray-2"
							/>
						</section>

						<CourseUpdates
							:course-name="course.data.name"
							:can-manage="isCourseAdmin"
						/>

						<CourseReviews
							:courseName="course.data.name"
							:avg_rating="course.data.rating"
							:membership="course.data.membership || null"
						/>
					</div>

					<aside class="lg:col-span-4 xl:col-span-4 space-y-6">
						<CourseCreatorCard :instructors="course.data.instructors || []" />
					</aside>
				</div>
			</div>

			<!-- Sub-View 2: Course Editor -->
			<div
				v-if="activeSubTab === 'editor'"
				class="min-h-[700px] h-[calc(100vh-180px)] border border-slate-200 rounded-xl overflow-hidden bg-white shadow-xs flex flex-col"
			>
				<CourseEditor
					ref="courseEditorRef"
					:course="course"
					v-model:selected="editorSelected"
				/>
			</div>

			<!-- Sub-View 3: Course Settings Form -->
			<div
				v-if="activeSubTab === 'settings'"
				class="min-h-[700px] border border-slate-200 rounded-xl overflow-hidden bg-white shadow-xs flex flex-col"
			>
				<CourseForm
					ref="courseFormRef"
					:course="course"
				/>
			</div>

			<!-- Sub-View 4: Course Grading + Gradebook -->
			<div v-if="activeSubTab === 'grading'" class="min-h-[700px]">
				<GradingSettings :courseName="course.data.name" />
			</div>

			<LessonHelp v-model="showLessonHelp" />
		</div>

		<!-- Student / Learner View -->
		<div
			v-else
			class="flex flex-col md:flex-row items-start justify-between w-full gap-x-8 gap-y-8"
		>
			<div class="md:w-2/3 space-y-10 min-w-0">
				<section class="space-y-4">
					<div class="flex flex-wrap items-center gap-x-3 gap-y-2">
						<h1 class="text-4xl-semibold text-ink-gray-9">
							{{ course.data.title }}
						</h1>
						<Badge
							v-if="course.data.course_type"
							:theme="
								course.data.course_type === 'Featured'
									? 'cyan'
									: course.data.course_type === 'Paid'
										? 'blue'
										: 'green'
							"
							size="lg"
						>
							{{ course.data.course_type }}
						</Badge>
					</div>
					<div
						class="flex flex-wrap items-center gap-x-3 gap-y-2 text-ink-gray-7"
					>
						<template v-if="course.data.category">
							<router-link
								:to="{
									name: 'Courses',
									query: { category: course.data.category },
								}"
								class="flex items-center gap-1.5 font-medium hover:text-ink-gray-9"
							>
								<span class="lucide-tag size-4" />
								<span>{{ course.data.category }}</span>
							</router-link>
							<span class="lucide-dot size-5 text-ink-gray-7" />
						</template>
						<template v-if="Number(course.data.rating) > 0">
							<div class="flex items-center gap-1">
								<LucideStar class="size-4 text-transparent fill-yellow-500" />
								<span class="font-medium text-ink-gray-9">{{
									formatRating(course.data.rating)
								}}</span>
								<span v-if="course.data.rating_count">
									({{ formatAmount(course.data.rating_count) }})
								</span>
							</div>
							<span class="lucide-dot size-5 text-ink-gray-7" />
						</template>
						<template v-if="course.data.enrollments">
							<div class="flex items-center gap-1.5">
								<span class="lucide-users-round size-4" />
								<span
									>{{ formatAmount(course.data.enrollments) }}
									{{ __('Students') }}</span
								>
							</div>
							<span class="lucide-dot size-5 text-ink-gray-7" />
						</template>
						<div
							v-if="course.data.instructors?.length"
							class="flex items-center"
						>
							<span
								class="h-6 me-1"
								:class="{
									'avatar-group overlap': course.data.instructors.length > 1,
								}"
							>
								<UserAvatar
									v-for="instructor in course.data.instructors"
									:key="instructor.name"
									:user="instructor"
								/>
							</span>
							<CourseInstructors :instructors="course.data.instructors" />
						</div>
					</div>
					<div v-if="course.data.tags" class="flex flex-wrap gap-2">
						<Badge
							v-for="tag in course.data.tags.split(', ')"
							:key="tag"
							theme="gray"
							size="lg"
						>
							{{ tag }}
						</Badge>
					</div>
					<div
						v-if="course.data.license && course.data.license !== 'All Rights Reserved'"
						class="flex flex-wrap items-center gap-1 text-sm text-ink-gray-7"
					>
						<span class="lucide-scale size-4" />
						<a
							v-if="course.data.license_url"
							:href="course.data.license_url"
							target="_blank"
							rel="noopener noreferrer"
							class="font-medium hover:text-ink-gray-9"
						>
							{{ course.data.license }}
						</a>
						<span v-else>{{ course.data.license }}</span>
					</div>
					<p
						v-if="course.data.short_introduction"
						class="text-ink-gray-7 leading-6"
					>
						{{ course.data.short_introduction }}
					</p>
					<div class="md:hidden">
						<CourseCardOverlay :course="course" />
					</div>
				</section>

				<section
					v-if="needsUpgrade"
					class="rounded-xl border border-[#DDE5ED] bg-gradient-to-r from-[#0B214D] to-[#132D63] p-6 text-white shadow-[0_8px_24px_rgba(11,33,77,0.18)]"
				>
					<div class="text-xs font-bold uppercase tracking-[0.14em] text-[#00A9D6]">
						{{ __('Featured Course') }}
					</div>
					<h2
						class="mt-2 text-2xl font-bold leading-snug [font-family:'Manrope',sans-serif]"
					>
						{{ __('Lessons are free. Quizzes, assignments & certificate need an upgrade.') }}
					</h2>
					<p class="mt-3 max-w-2xl text-[15px] leading-[1.7] text-slate-300">
						{{
							__(
								'You are enrolled in this Featured course. Watch every chapter and lesson at no cost. To attempt quizzes, submit assignments and earn the certificate of completion, complete the one-time upgrade payment.'
							)
						}}
					</p>
					<router-link
						:to="{
							name: 'Billing',
							params: { type: 'course', name: course.data.name },
						}"
						class="mt-6 inline-flex items-center justify-center gap-2 rounded-[10px] bg-[#00A9D6] px-6 py-3 text-base font-bold text-[#0B214D] shadow-[0_4px_12px_rgba(0,169,214,0.25)] transition-colors duration-200 hover:bg-[#37C6EA]"
					>
						<span class="lucide-lock size-4" />
						{{ __('Upgrade Now') }}
						<span v-if="course.data.price" class="font-semibold">
							{{ course.data.price }}
						</span>
					</router-link>
				</section>

				<section>
					<div class="flex items-baseline justify-between gap-4 mb-4">
						<h2 class="text-3xl-semibold text-ink-gray-9">
							{{ __('Course content') }}
						</h2>
						<div class="text-base text-ink-gray-5">
							{{ outlineStats }}
						</div>
					</div>
					<div class="border rounded-md p-2">
						<SkeletonLoader
							v-if="outline.loading && !outline.data"
							variant="list"
							:count="6"
						/>
						<div
							v-else-if="!hasCourseContent"
							class="flex items-center justify-center px-4 py-10 text-center"
						>
							<span class="text-sm text-ink-gray-5">
								{{ __('Course Content coming soon!') }}
							</span>
						</div>
						<CourseOutline
							v-else
							:courseName="course.data.name"
							:getProgress="course.data.membership ? true : false"
							:editorLinks="false"
							:allowEdit="false"
						/>
					</div>
				</section>

				<section v-if="course.data.description" class="space-y-3">
					<h2 class="text-3xl-semibold text-ink-gray-9">
						{{ __('About this course') }}
					</h2>
					<div
						v-html="sanitizeRichHTML(course.data.description)"
						class="ProseMirror prose prose-sm max-w-none !whitespace-normal prose-table:table-fixed prose-td:p-2 prose-th:p-2 prose-td:border prose-th:border prose-td:border-outline-gray-2 prose-th:border-outline-gray-2 prose-td:relative prose-th:relative prose-th:bg-surface-gray-2"
					/>
				</section>

				<CourseUpdates
					:course-name="course.data.name"
					:can-manage="isCourseAdmin"
				/>

				<CourseReviews
					:courseName="course.data.name"
					:avg_rating="course.data.rating"
					:membership="course.data.membership || null"
				/>

				<StudentGradePanel
					v-if="course.data.grading_enabled"
					:courseName="course.data.name"
				/>
			</div>

			<aside
				class="hidden md:flex w-80 shrink-0 flex-col space-y-6 self-start sticky top-5"
			>
				<CourseCardOverlay :course="course" />
				<CourseCreatorCard :instructors="course.data.instructors || []" />
			</aside>
		</div>

		<RelatedCourses :courseName="course.data.name" class="mt-12" />
	</div>
</template>

<script setup lang="ts">
import { sanitizeRichHTML } from '@/utils/sanitizeRichHTML'
import { computed, inject, ref, watch } from 'vue'
import { createResource, Badge, Button, Dropdown, Tooltip, toast } from 'frappe-ui'
import { useRoute, useRouter } from 'vue-router'
import { formatAmount, formatRating } from '@/utils/'
import type {
	CourseDetails,
	OutlineChapter,
	Resource,
	SessionUser,
} from '@/types'
import CourseCardOverlay from '@/components/CourseCardOverlay.vue'
import CourseOutline from '@/components/CourseOutline.vue'
import SkeletonLoader from '@/components/SkeletonLoader.vue'
import CourseReviews from '@/components/CourseReviews.vue'
import CourseInstructors from '@/components/CourseInstructors.vue'
import CourseCreatorCard from '@/components/CourseCreatorCard.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import RelatedCourses from '@/components/RelatedCourses.vue'
import CourseUpdates from '@/pages/Courses/components/CourseUpdates.vue'
import CourseEditor from '@/pages/Courses/CourseEditor.vue'
import CourseForm from '@/pages/Courses/CourseForm.vue'
import GradingSettings from '@/components/GradingSettings.vue'
import StudentGradePanel from '@/components/StudentGradePanel.vue'
import LessonHelp from '@/components/LessonHelp.vue'
import ShortcutTooltip from '@/components/ShortcutTooltip.vue'

const props = defineProps<{
	course: Resource<CourseDetails | null>
}>()

const router = useRouter()
const route = useRoute()

type SubTab = 'outline' | 'editor' | 'settings' | 'grading'
const activeSubTab = ref<SubTab>('outline')

interface EditorSelection {
	chapterNumber: string
	lessonNumber: string
	number: string
	title?: string
}
const editorSelected = ref<EditorSelection | null>(null)
const showLessonHelp = ref(false)

const courseEditorRef = ref<any>(null)
const courseFormRef = ref<any>(null)

const syncFromRoute = () => {
	const hash = (route.hash || '').replace('#', '').toLowerCase()
	if (hash === 'course editor' || hash === 'editor' || route.query.editLesson) {
		activeSubTab.value = 'editor'
	} else if (hash === 'settings') {
		activeSubTab.value = 'settings'
	} else if (hash === 'grading') {
		activeSubTab.value = 'grading'
	} else if (hash === 'outline' || hash === 'overview') {
		activeSubTab.value = 'outline'
	}
}

watch(() => [route.hash, route.query.editLesson], syncFromRoute, { immediate: true })

const switchSubTab = (tab: SubTab) => {
	activeSubTab.value = tab
	if (tab === 'editor') {
		router.replace({ query: route.query, hash: '#course editor' })
	} else if (tab === 'settings') {
		router.replace({ query: route.query, hash: '#settings' })
	} else if (tab === 'grading') {
		router.replace({ query: route.query, hash: '#grading' })
	} else {
		router.replace({ query: route.query, hash: '#overview' })
	}
}

const publishToggle = createResource({
	url: 'frappe.client.set_value',
	makeParams() {
		return {
			doctype: 'LMS Course',
			name: props.course.data?.name,
			fieldname: 'published',
			value: props.course.data?.published ? 0 : 1,
		}
	},
	onSuccess() {
		toast.success(
			props.course.data?.published ? __('Course unpublished') : __('Course published')
		)
		props.course.reload()
	},
	onError(err: { messages?: string[] } | string) {
		const msg =
			typeof err === 'string'
				? err
				: err.messages?.[0] ?? __('Could not update publish status')
		toast.error(msg)
	},
}) as Resource<unknown>

function togglePublishCourse() {
	publishToggle.submit()
}

const courseOptions = computed(() => {
	const menu = courseFormRef.value?.courseMenu ?? []
	return [
		{
			label: props.course.data?.published
				? __('Unpublish course')
				: __('Publish course'),
			icon: props.course.data?.published ? 'lucide-globe-lock' : 'lucide-globe',
			onClick: () => togglePublishCourse(),
		},
		...menu,
	]
})

const user = inject<SessionUser>('$user')

const isCourseInstructor = computed<boolean>(() =>
	(props.course.data?.instructors || []).some(
		(i) => i.name === user?.data?.name
	)
)

const isCourseAdmin = computed<boolean>(
	() => Boolean(user?.data?.is_moderator) || isCourseInstructor.value
)

const needsUpgrade = computed<boolean>(() =>
	Boolean(
		props.course.data?.course_type === 'Featured' &&
			props.course.data?.membership &&
			!props.course.data?.has_full_access
	)
)

const outline = createResource({
	url: 'lms.lms.utils.get_course_outline',
	makeParams() {
		return { course: props.course.data?.name, progress: false }
	},
	auto: false,
}) as Resource<OutlineChapter[]>

watch(
	() => props.course.data?.name,
	(name) => {
		if (name) outline.fetch()
	},
	{ immediate: true }
)

const outlineStats = computed(() => {
	const chapters = outline.data || []
	const lessonCount = chapters.reduce(
		(acc, c) => acc + (c.lessons?.length || 0),
		0
	)
	const parts: string[] = []
	if (chapters.length) {
		parts.push(
			`${chapters.length} ${
				chapters.length === 1 ? __('section') : __('sections')
			}`
		)
	}
	if (lessonCount) {
		parts.push(
			`${lessonCount} ${lessonCount === 1 ? __('lesson') : __('lessons')}`
		)
	}
	return parts.join(' • ')
})

const hasCourseContent = computed(() => {
	const chapters = outline.data || []
	const lessonCount = chapters.reduce(
		(acc, c) => acc + (c.lessons?.length || 0),
		0
	)
	return chapters.length > 0 && lessonCount > 0
})
</script>
