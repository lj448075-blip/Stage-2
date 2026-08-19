<template>
  <el-form
    ref="formRef"
    :model="localModel"
    :rules="rules"
    label-width="90px"
    label-position="right"
    @submit.prevent="$emit('submit')"
  >
    <el-form-item label="合同名称" prop="name">
      <el-input v-model="localModel.name" maxlength="255" show-word-limit />
    </el-form-item>

    <el-form-item label="合同类型" prop="type">
      <el-select v-model="localModel.type" placeholder="请选择合同类型" style="width: 100%">
        <el-option
          v-for="t in CONTRACT_TYPE_OPTIONS"
          :key="t"
          :label="t"
          :value="t"
        />
      </el-select>
    </el-form-item>

    <el-form-item label="对方名称">
      <el-input v-model="localModel.counterparty" maxlength="255" placeholder="可选" />
    </el-form-item>

    <el-form-item label="合同金额">
      <el-input-number
        v-model="localModel.amount"
        :min="0"
        :precision="2"
        :step="1000"
        placeholder="可选"
        style="width: 100%"
      />
    </el-form-item>

    <el-form-item label="签署日期">
      <el-date-picker
        v-model="localModel.signed_date"
        type="date"
        placeholder="可选"
        value-format="YYYY-MM-DD"
        style="width: 100%"
      />
    </el-form-item>

    <el-form-item label="备注">
      <el-input
        v-model="localModel.note"
        type="textarea"
        :rows="2"
        maxlength="1000"
        show-word-limit
        placeholder="可选"
      />
    </el-form-item>

    <el-form-item>
      <el-button type="primary" @click="handleSubmit" :loading="submitting" :disabled="submitting">
        确认上传
      </el-button>
      <el-button @click="$emit('cancel')" :disabled="submitting">取消</el-button>
    </el-form-item>
  </el-form>
</template>

<script setup lang="ts">
import { reactive, watch, ref } from "vue";
import type { FormInstance, FormRules } from "element-plus";
import type { ContractCreatePayload, ContractType } from "@/types/contract";
import { CONTRACT_TYPE_OPTIONS } from "@/types/contract";

const props = defineProps<{
  modelValue: ContractCreatePayload;
  filename: string;
  submitting?: boolean;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", value: ContractCreatePayload): void;
  (e: "submit"): void;
  (e: "cancel"): void;
}>();

const formRef = ref<FormInstance>();

/** 校验并返回合法的 ContractType，非法值返回默认 "其他" */
function resolveContractType(value: string): ContractType {
  return (CONTRACT_TYPE_OPTIONS as readonly string[]).includes(value)
    ? (value as ContractType)
    : "其他";
}

const localModel = reactive<ContractCreatePayload>({
  name: props.modelValue.name || props.filename.replace(/\.[^.]+$/, "") || "",
  type: resolveContractType(props.modelValue.type),
  counterparty: props.modelValue.counterparty,
  amount: props.modelValue.amount,
  signed_date: props.modelValue.signed_date,
  note: props.modelValue.note,
});

// 当 filename 变化时，自动填充默认名称
watch(
  () => props.filename,
  (name) => {
    const withoutExt = name.replace(/\.[^.]+$/, "");
    if (!localModel.name || localModel.name === withoutExt) {
      localModel.name = withoutExt;
    }
  },
);

const rules: FormRules = {
  name: [
    { required: true, message: "请输入合同名称", trigger: "blur" },
    { max: 255, message: "合同名称不能超过 255 个字符", trigger: "blur" },
  ],
  type: [
    { required: true, message: "请选择合同类型", trigger: "change" },
  ],
};

// 同步到父组件，确保 null 值被转换为 undefined
watch(localModel, (val) => {
  emit("update:modelValue", {
    name: val.name,
    type: val.type,
    counterparty: val.counterparty ?? undefined,
    amount: val.amount ?? undefined,
    signed_date: val.signed_date ?? undefined,
    note: val.note ?? undefined,
  });
});

async function handleSubmit() {
  if (!formRef.value) return;
  try {
    await formRef.value.validate();
    emit("submit");
  } catch {
    // 验证失败 — Element Plus 已显示内联错误信息
  }
}
</script>
