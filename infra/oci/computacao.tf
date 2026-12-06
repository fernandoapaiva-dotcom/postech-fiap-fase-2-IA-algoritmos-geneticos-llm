# =============================================================================
# Computação: modelo de VM, pool de VMs e AUTOSCALING
# -----------------------------------------------------------------------------
# 1. instance_configuration = a "receita" de cada VM (ARM A1, Ubuntu, script de
#    inicialização que instala o Docker e sobe a API).
# 2. instance_pool = o grupo de VMs criadas a partir da receita, já registrado
#    no Load Balancer (VM nova entra no balanceamento sozinha).
# 3. autoscaling = a regra que aumenta/diminui o pool conforme a CPU.
#    É isto que torna a escalabilidade AUTOMÁTICA (requisito 2 do TC).
# =============================================================================

# Availability domains da região
data "oci_identity_availability_domains" "ads" {
  compartment_id = var.tenancy_ocid
}

# Imagem Ubuntu 24.04 mais recente para ARM (A1)
data "oci_core_images" "ubuntu_arm" {
  compartment_id           = var.compartment_ocid
  operating_system         = "Canonical Ubuntu"
  operating_system_version = "24.04"
  shape                    = "VM.Standard.A1.Flex"
  sort_by                  = "TIMECREATED"
  sort_order               = "DESC"
}

locals {
  availability_domain = data.oci_identity_availability_domains.ads.availability_domains[var.indice_availability_domain].name

  # Script executado no primeiro boot de cada VM (ver inicializacao.sh)
  script_inicializacao = templatefile("${path.module}/inicializacao.sh", {
    repo_url     = var.repo_url
    llm_api_key  = var.llm_api_key
    llm_base_url = var.llm_base_url
    llm_modelo   = var.llm_modelo
  })

  metadados = merge(
    { user_data = base64encode(local.script_inicializacao) },
    var.ssh_public_key == "" ? {} : { ssh_authorized_keys = var.ssh_public_key }
  )
}

resource "oci_core_instance_configuration" "api" {
  compartment_id = var.compartment_ocid
  display_name   = "${local.prefixo}-receita-vm"

  instance_details {
    instance_type = "compute"

    launch_details {
      compartment_id = var.compartment_ocid
      shape          = "VM.Standard.A1.Flex"
      metadata       = local.metadados

      shape_config {
        ocpus         = var.ocpus_por_vm
        memory_in_gbs = var.memoria_gb_por_vm
      }

      # Sem boot_volume_size_in_gbs: a API exige no mínimo 50 GB quando o tamanho é
      # informado. Sem ele, a VM usa o tamanho padrão da imagem (~47 GB), que é
      # aceito e economiza a cota de armazenamento do Always Free.
      source_details {
        source_type = "image"
        image_id    = data.oci_core_images.ubuntu_arm.images[0].id
      }

      create_vnic_details {
        assign_public_ip = true
      }

      # O agente de monitoramento envia a métrica de CPU que o autoscaling usa
      agent_config {
        is_monitoring_disabled = false
        is_management_disabled = false
      }
    }
  }
}

resource "oci_core_instance_pool" "api" {
  compartment_id            = var.compartment_ocid
  display_name              = "${local.prefixo}-pool"
  instance_configuration_id = oci_core_instance_configuration.api.id
  size                      = var.min_vms

  placement_configurations {
    availability_domain = local.availability_domain
    primary_subnet_id   = oci_core_subnet.publica.id
  }

  # Toda VM do pool entra automaticamente no backend do Load Balancer, porta 8000
  load_balancers {
    load_balancer_id = oci_load_balancer_load_balancer.lb.id
    backend_set_name = oci_load_balancer_backend_set.api.name
    port             = 8000
    vnic_selection   = "PrimaryVnic"
  }

  # O tamanho passa a ser controlado pelo autoscaling, não pelo Terraform
  lifecycle {
    ignore_changes = [size]
  }
}

resource "oci_autoscaling_auto_scaling_configuration" "api" {
  count = var.usar_autoscaling ? 1 : 0

  compartment_id       = var.compartment_ocid
  display_name         = "${local.prefixo}-autoscaling"
  is_enabled           = true
  cool_down_in_seconds = 300 # espera 5 min entre ajustes (mínimo da OCI), dá tempo de a VM nova subir

  auto_scaling_resources {
    id   = oci_core_instance_pool.api.id
    type = "instancePool"
  }

  policies {
    display_name = "por-cpu"
    policy_type  = "threshold"

    capacity {
      initial = var.min_vms
      min     = var.min_vms
      max     = var.max_vms
    }

    rules {
      display_name = "sobe-com-cpu-alta"
      action {
        type  = "CHANGE_COUNT_BY"
        value = 1
      }
      metric {
        metric_type = "CPU_UTILIZATION"
        threshold {
          operator = "GT"
          value    = var.cpu_para_subir
        }
      }
    }

    rules {
      display_name = "desce-com-cpu-baixa"
      action {
        type  = "CHANGE_COUNT_BY"
        value = -1
      }
      metric {
        metric_type = "CPU_UTILIZATION"
        threshold {
          operator = "LT"
          value    = var.cpu_para_descer
        }
      }
    }
  }
}
