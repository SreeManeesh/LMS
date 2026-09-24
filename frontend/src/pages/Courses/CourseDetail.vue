<template>
	<div
		class="flex flex-col"
		:class="flowsWithPage ? 'min-h-full shrink-0' : 'h-full'"
	>
		<LayoutHeader :isLoading="!course.data">
			<template #left-header>
				<!-- Breadcrumbs plus a badge do not fit 390px beside the actions, so
				     a phone gets a single back-link carrying the course title. -->
				<router-link
					v-if="isMobile"
					:to="{ name: 'Courses' }"
					class="flex min-w-0 items-center gap-1 text-ink-gray-9"
				>
					<span class="lucide-chevron-left size-4 shrink-0" />
					<span class="truncate text-p-base-medium">
						{{ course.data?.title }}
					</span>
				</router-link>
				<template v-else>
					<BackButton />
					<Breadcrumbs class="h-7" :items="breadcrumbs" />
					<Badge v-if="course.data?.published" theme="green">
						{{ __('Published') }}
					</Badge>
				</template>
			</template>
			<template #right-header>
				<Button
					v-if="tabIndex === 1 && course.data && isMobile"
					variant="outline"
					class="!size-9"
					:tooltip="__('Enroll')"
					@click="courseDashboardRef?.openEnrollModal()"
				>
					<template #icon>
						<span class="lucide-plus size-4" />
					</template>
				</Button>
				<Button
					v-else-if="tabIndex === 1 && course.data"
					variant="outline"
					@click="courseDashboardRef?.openEnrollModal()"
				>
					<template #prefix>
						<span class="lucide-plus size-4" />
					</template>
					{{ __('Enroll') }}
				</Button>
			</template>
		</LayoutHeader>

		<div v-if="!isAdmin" class="flex-1 min-h-0">
			<CourseOverview v-if="course.data" :course="course" />
			<SkeletonLoader v-else variant="course-page" />
		</div>
		<div
			v-else
			class="relative flex flex-1 flex-col"
			:class="{ 'min-h-0': !flowsWithPage }"
		>
			<Tabs
				:tabs="tabs"
				v-model="tabIndex"
				class="course-tabs"
				:class="{ 'page-flow': flowsWithPage }"
			>
				<template #tab-item="{ tab }">
					<button
						class="flex items-center gap-1.5 whitespace-nowrap py-2.5 text-p-base text-ink-gray-5 duration-300 ease-in-out hover:text-ink-gray-9 data-[state=active]:text-ink-gray-9"
					>
						<span
							v-if="
								!isMobile &&
								typeof tab.icon === 'string' &&
								tab.icon.startsWith('lucide-')
							"
							class="size-4"
							:class="tab.icon"
						/>
						{{ tabDisplayLabel(tab.label) }}
					</button>
				</template>
				<template #tab-panel="{ tab }">
					<template v-if="course.data">
						<CourseDashboard
							v-if="tab.component === CourseDashboard"
							ref="courseDashboardRef"
							:course="course"
						/>
						<component v-else :is="tab.component" :course="course" />
					</template>
				</template>
			</Tabs>
		</div>
	</div>
</template>
<script setup lang="ts">
import { computed, inject, markRaw, onMounted, ref, watch } from 'vue'
import type { Ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import type { RouteLocationNormalizedLoadedGeneric, Router } from 'vue-router'
import {
	Badge,
	Breadcrumbs,
	Button,
	createResource,
	Tabs,
	usePageMeta,
} from 'frappe-ui'
import { sessionStore } from '@/stores/session'
import { useScreenSize } from '@/utils/composables'
import LayoutHeader from '@/components/Layouts/LayoutHeader.vue'
import CourseOverview from '@/pages/Courses/CourseOverview.vue'
import SkeletonLoader from '@/components/SkeletonLoader.vue'
import CourseDashboard from '@/pages/Courses/CourseDashboard.vue'
import BackButton from '@/components/BackButton.vue'
import type {
	CourseDetails,
	CourseInstructorInfo,
	Resource,
	SessionUser,
} from '@/types'

type Brand = { name?: string; logo?: string; favicon?: string }
interface TabDef {
	label: string
	component: ReturnType<typeof markRaw>
	icon: string
}

const { brand } = sessionStore() as { brand: Brand }
const router: Router = useRouter()
const route: RouteLocationNormalizedLoadedGeneric = useRoute()
const user = inject<SessionUser>('$user')!
const tabIndex: Ref<number> = ref(0)
const { isMobile } = useScreenSize()

const courseDashboardRef = ref<{ openEnrollModal: () => void } | null>(null)

const props = defineProps<{
	courseName: string
}>()

onMounted(() => {
	updateTabIndex()
})

const updateTabIndex = () => {
	const hash = (route.hash || '').replace('#', '').toLowerCase()
	if (hash === 'dashboard') {
		tabIndex.value = 1
	} else {
		tabIndex.value = 0
	}
}

watch(tabIndex, (newIdx) => {
	if (newIdx === 1) {
		if (route.hash !== '#dashboard') {
			router.push({ ...route, hash: '#dashboard' })
		}
	} else if (newIdx === 0) {
		const hash = (route.hash || '').replace('#', '').toLowerCase()
		if (hash === 'dashboard') {
			router.push({ ...route, hash: '#overview' })
		}
	}
})

// Switch tabs when the hash is changed programmatically (e.g. deep-links).
watch(() => route.hash, updateTabIndex)

const course = createResource({
	url: 'lms.lms.utils.get_course_details',
	cache: ['course', props.courseName],
	makeParams() {
		return {
			course: props.courseName,
		}
	},
	auto: true,
}) as Resource<CourseDetails | null>

const tabs = ref<TabDef[]>([
	{
		label: __('Overview'),
		component: markRaw(CourseOverview),
		icon: 'lucide-list',
	},
	{
		label: __('Dashboard'),
		component: markRaw(CourseDashboard),
		icon: 'lucide-trending-up',
	},
])

function tabDisplayLabel(label: string): string {
	return label
}

const flowsWithPage = computed<boolean>(() => {
	if (!isMobile.value) return false
	return tabs.value[tabIndex.value]?.component === CourseOverview
})

watch(
	() => props.courseName,
	() => {
		course.reload()
	}
)

watch(course, () => {
	if (!isAdmin.value && !course.data?.published && !course.data?.upcoming) {
		router.push({
			name: 'Courses',
		})
	}
})

const isInstructor = (): boolean => {
	let user_is_instructor = false
	course.data?.instructors.forEach((instructor: CourseInstructorInfo) => {
		if (!user_is_instructor && instructor.name == user.data?.name) {
			user_is_instructor = true
		}
	})
	return user_is_instructor
}

const isAdmin = computed<boolean>(() => {
	return Boolean(user.data?.is_moderator) || isInstructor()
})

const breadcrumbs = computed(() => {
	const crumbs: {
		label: string
		route: { name: string; params?: Record<string, string> }
	}[] = [{ label: __('Courses'), route: { name: 'Courses' } }]
	if (course.data) {
		crumbs.push({
			label: course.data.title,
			route: { name: 'CourseDetail', params: { courseName: course.data.name } },
		})
	}
	return crumbs
})

usePageMeta(() => {
	return {
		title: course.data?.title,
		icon: brand.favicon,
	}
})
</script>

<style scoped>
/* frappe-ui Tabs: TabsContent has no flex-1, so when the active panel's
   content is intrinsically tall (Course editor with many lessons), the
   flex-col layout shrinks the TabsList strip. Pin it so the strip keeps
   its content height. */
:deep([role='tablist']) {
	flex-shrink: 0;
	padding-inline: 1.5rem;
}

/* frappe-ui TabsContent is `flex flex-col` with no flex-1, so the active
   panel collapses to its content height and the editor's `flex-1 min-h-0`
   grid has no space to fill. Stretch the active panel to fill TabsRoot. */
:deep([role='tabpanel'][data-state='active']) {
	flex: 1 1 0%;
	min-height: 0;
}

/* ...except on the tabs that flow with the page: there the panel must size to
   its content and let the overflow reach MobileLayout's #scrollContainer, so
   both TabsRoot's `overflow-hidden` and TabsContent's `overflow-auto` are
   released too. Without all three the panel stays a nested scroll box and the
   page itself has no scroll range, which is what pins the URL bar open. */
.course-tabs.page-flow {
	overflow: visible;
}

.course-tabs.page-flow :deep([role='tabpanel'][data-state='active']) {
	flex: none;
	min-height: auto;
	overflow: visible;
}

/* Mobile: tighten the tablist gap/padding so all four tabs fit the viewport
   without horizontal scroll. */
@media (max-width: 639px) {
	.course-tabs :deep([role='tablist']) {
		gap: 1rem;
		padding-inline: 0.75rem;
	}
}
</style>
