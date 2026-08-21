<template>
	<SettingsLayout :title="label" :description="__(description)">
		<div class="flex flex-col gap-3 max-w-xl">
			<div
				class="flex items-center gap-2 text-ink-red-7 border border-outline-red-2 bg-surface-red-1 rounded-lg px-3 py-2"
			>
				<span class="lucide-alert-triangle size-4" />
				<span class="text-sm leading-5">
					{{
						__(
							'This deletes the demo course "A guide to Frappe Learning" along with all its associated data. This action cannot be undone.'
						)
					}}
				</span>
			</div>
			<Button
				variant="solid"
				theme="red"
				class="w-fit"
				:loading="clearing"
				@click="confirmClear"
			>
				<template #prefix>
					<span class="lucide-trash-2 size-4" />
				</template>
				{{ __('Clear Demo Data') }}
			</Button>
		</div>
	</SettingsLayout>
</template>
<script setup>
import { ref } from 'vue'
import { Button, call, toast } from 'frappe-ui'
import { createDialog } from '@/utils/dialogs'
import SettingsLayout from '@/components/Layouts/SettingsLayout.vue'

defineProps({
	label: {
		type: String,
		required: true,
	},
	description: {
		type: String,
		default: '',
	},
})

const clearing = ref(false)
const $dialog = createDialog

const confirmClear = () => {
	$dialog({
		title: __('Confirm clearing demo data?'),
		message: __(
			'Are you sure you want to clear the demo data? This would delete the course "A guide to Frappe Learning" along with all its associated data. This action cannot be undone.'
		),
		actions: [
			{
				label: __('Confirm'),
				theme: 'red',
				variant: 'solid',
				onClick(close) {
					clearDemoData()
					close()
				},
			},
		],
	})
}

const clearDemoData = () => {
	clearing.value = true
	call('lms.lms.api.clear_demo_data')
		.then(() => {
			window.location.href = '/lms'
			toast.success(__('Demo data cleared successfully'))
		})
		.catch((error) => {
			clearing.value = false
			toast.error(__(error.message || 'Error clearing demo data'))
			console.error('Error clearing demo data:', error)
		})
}
</script>