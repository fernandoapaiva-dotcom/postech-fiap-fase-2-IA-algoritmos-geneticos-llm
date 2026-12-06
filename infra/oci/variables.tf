# =============================================================================
# Variáveis: tudo que pode mudar sem mexer no resto do código
# =============================================================================

# --- Preenchidas automaticamente pelo Resource Manager -----------------------
variable "tenancy_ocid" {
  description = "OCID do tenancy (preenchido pelo Resource Manager)"
  type        = string
}

variable "compartment_ocid" {
  description = "Compartimento onde os recursos serão criados"
  type        = string
}

variable "region" {
  description = "Região da OCI (ex.: sa-saopaulo-1). Precisa ser a sua HOME REGION para usar o Always Free."
  type        = string
}

# --- Aplicação ---------------------------------------------------------------
variable "repo_url" {
  description = "Repositório público do projeto (cada VM clona e faz o build da API ao ligar)"
  type        = string
  default     = "https://github.com/fernandoapaiva-dotcom/postech-fiap-fase-2-IA-algoritmos-geneticos-llm.git"
}

variable "llm_api_key" {
  description = "Chave do Groq usada pelo /explicar. Sensível: não vai para o Git. Use uma chave só para a nuvem."
  type        = string
  sensitive   = true
}

variable "llm_base_url" {
  description = "Endpoint compatível com a API da OpenAI"
  type        = string
  default     = "https://api.groq.com/openai/v1"
}

variable "llm_modelo" {
  description = "Modelo da LLM"
  type        = string
  default     = "openai/gpt-oss-120b"
}

# --- Tamanho e escala --------------------------------------------------------
# Limite Always Free de Ampere A1 desde ago/2026: 2 OCPUs e 12 GB no total.
# Por isso cada VM tem 1 OCPU / 6 GB e o pool vai de 1 a 2 VMs.
variable "ocpus_por_vm" {
  type    = number
  default = 1
}

variable "memoria_gb_por_vm" {
  type    = number
  default = 6
}

variable "min_vms" {
  description = "Menor número de VMs (nunca fica sem atender)"
  type        = number
  default     = 1
}

variable "max_vms" {
  description = "Maior número de VMs que o autoscaling pode criar (2 cabe no Always Free)"
  type        = number
  default     = 2
}

variable "cpu_para_subir" {
  description = "Se a CPU média passar deste valor (%), o autoscaling cria mais 1 VM"
  type        = number
  default     = 60
}

variable "cpu_para_descer" {
  description = "Se a CPU média ficar abaixo deste valor (%), o autoscaling remove 1 VM"
  type        = number
  default     = 20
}

variable "usar_autoscaling" {
  description = "PLANO B: false = sem autoscaling (pool fixo com min_vms). Use se o autoscaling der erro na sua conta."
  type        = bool
  default     = true
}

# --- Opcionais ---------------------------------------------------------------
variable "indice_availability_domain" {
  description = "Troque para 1 ou 2 se aparecer 'Out of host capacity' (só em regiões com mais de um AD)"
  type        = number
  default     = 0
}

variable "ssh_public_key" {
  description = "Opcional: sua chave SSH pública para entrar nas VMs (deixe vazio se não precisar)"
  type        = string
  default     = ""
}
