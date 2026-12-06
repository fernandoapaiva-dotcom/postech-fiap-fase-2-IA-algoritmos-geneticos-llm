# =============================================================================
# Saídas: o que aparece no fim do "Apply"
# =============================================================================
output "endereco_api" {
  description = "Abra no navegador (pode levar ~5 min após o Apply até a API ficar saudável)"
  value       = "http://${oci_load_balancer_load_balancer.lb.ip_address_details[0].ip_address}/docs"
}

output "ip_load_balancer" {
  value = oci_load_balancer_load_balancer.lb.ip_address_details[0].ip_address
}

output "autoscaling" {
  value = var.usar_autoscaling ? "ligado: ${var.min_vms} a ${var.max_vms} VMs, sobe com CPU > ${var.cpu_para_subir}%, desce com CPU < ${var.cpu_para_descer}%" : "desligado (plano B): pool fixo com ${var.min_vms} VM(s)"
}
