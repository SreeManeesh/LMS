<template>
	<Dialog
		v-model:open="show"
		:title="update ? __('Edit update') : __('New update')"
		size="xl"
		:actions="[
			{
				label: __('Save'),
				variant: 'solid',
				onClick: () => save(),
			},
		]"
	>
		<template #default>
			<div class="flex flex-col gap-4">
				<FormControl
					:label="__('Title')"
					type="text"
					v-model="form.title"
					:required="true"
				/>
				<FormControl
					:label="__('Pinned')"
					type="checkbox"
					v-model="form.pinned"
					:description="__('Show this update at the top of the list.')"
				/>
				<div class="mb-4">
					<div class="mb-1.5 text-p-sm-medium text-ink-gray-7">
						{{ __('Message') }}
						<span class="text-ink-red-6">*</span>
					</div>
					<RichTextEditor
						:content="form.message"
						:fixedMenu="true"
						@change="(val) => (form.message = val)"
						editorClass="prose-sm py-2 px-2 min-h-[200px] border-outline-gray-2 hover:border-outline-gray-3 rounded-b-md bg-surface-gray-3"
					/>
				</div>
			</div>
		</template>
	</Dialog>
</template>
<script setup lang="ts">
import { Dialog, FormControl, createResource, toast } from 'frappe-ui'
import { reactive, watch } from 'vue'
import RichTextEditor from '@/components/RichTextEditor.vue'

interface CourseUpdateInput {
	name: string
	title: string
	message: string
	pinned: 0 | 1
}

const show = defineModel()
const emit = defineEmits<{ (e: 'saved'): void }>()

const props = defineProps<{
	course: string
	update?: CourseUpdateInput | null
}>()

const form = reactive({ title: '', message: '', pinned: false })

watch(
	() => props.update,
	(u) => {
		form.title = u?.title ?? ''
		form.message = u?.message ?? ''
		form.pinned = Boolean(u?.pinned)
	},
	{ immediate: true }
)

// Reopening for a fresh create must not keep the previous update's values.
watch(show, (open) => {
	if (open && !props.update) {
		form.title = ''
		form.message = ''
		form.pinned = false
	}
})

const saveResource = createResource({
	url: 'lms.lms.api.save_course_update',
	onSuccess() {
		toast.success(__('Course update saved'))
		show.value = false
		emit('saved')
	},
	onError(err: { messages?: string[] } | string) {
		const msg =
			typeof err === 'string' ? err : err.messages?.[0] ?? __('Could not save update')
		toast.error(msg)
	},
})

const save = () => {
	if (!form.title?.trim()) {
		toast.error(__('Title is required'))
		return
	}
	if (!form.message?.trim()) {
		toast.error(__('Message is required'))
		return
	}
	saveResource.submit({
		course: props.course,
		title: form.title,
		message: form.message,
		pinned: form.pinned ? 1 : 0,
		...(props.update ? { name: props.update.name } : {}),
	})
}
</script>