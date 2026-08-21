<template>
	<SettingsLayout :title="label" :description="__(description)">
		<div class="flex flex-col gap-3 max-w-xl">
			<p class="text-p-base text-ink-gray-7 leading-5">
				{{ __('Import data from a spreadsheet into Frappe Data Import.') }}
			</p>
			<Button variant="solid" theme="blue" class="w-fit" @click="goToDataImport">
				<template #prefix>
					<span class="lucide-arrow-down-to-line size-4" />
				</template>
				{{ __('Go to Data Import') }}
			</Button>
		</div>
	</SettingsLayout>
</template>
<script setup>
import { useRouter } from 'vue-router'
import { Button } from 'frappe-ui'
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

const router = useRouter()

function goToDataImport() {
	router.push({ name: 'DataImportList', query: { step: 'list' } })
}
</script>