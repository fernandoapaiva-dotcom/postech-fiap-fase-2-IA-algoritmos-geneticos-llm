# =============================================================================
# Rede: VCN, internet gateway, rota e regras de firewall (security list)
# -----------------------------------------------------------------------------
# Uma sub-rede pública só, para manter simples:
#   - o Load Balancer recebe o público na porta 80;
#   - as VMs só aceitam a porta 8000 vinda de DENTRO da rede (do Load Balancer);
#   - as VMs têm IP público apenas para SAIR para a internet
#     (baixar pacotes, clonar o repositório e chamar a LLM).
# =============================================================================
locals {
  cidr_vcn = "10.0.0.0/16"
  prefixo  = "tc-fase2"
}

resource "oci_core_vcn" "vcn" {
  compartment_id = var.compartment_ocid
  cidr_blocks    = [local.cidr_vcn]
  display_name   = "${local.prefixo}-vcn"
  dns_label      = "tcfase2"
}

resource "oci_core_internet_gateway" "igw" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.vcn.id
  display_name   = "${local.prefixo}-igw"
  enabled        = true
}

resource "oci_core_route_table" "publica" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.vcn.id
  display_name   = "${local.prefixo}-rotas"

  route_rules {
    destination       = "0.0.0.0/0"
    destination_type  = "CIDR_BLOCK"
    network_entity_id = oci_core_internet_gateway.igw.id
  }
}

resource "oci_core_security_list" "regras" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.vcn.id
  display_name   = "${local.prefixo}-firewall"

  # Saída liberada (pacotes, GitHub, Groq)
  egress_security_rules {
    destination = "0.0.0.0/0"
    protocol    = "all"
  }

  # Porta 80: o público acessa o Load Balancer
  ingress_security_rules {
    source   = "0.0.0.0/0"
    protocol = "6" # TCP
    tcp_options {
      min = 80
      max = 80
    }
  }

  # Porta 8000: só de dentro da VCN (Load Balancer -> API). A API não fica exposta direto.
  ingress_security_rules {
    source   = local.cidr_vcn
    protocol = "6"
    tcp_options {
      min = 8000
      max = 8000
    }
  }

  # Porta 22 (SSH): só se você informar uma chave SSH
  dynamic "ingress_security_rules" {
    for_each = var.ssh_public_key == "" ? [] : [1]
    content {
      source   = "0.0.0.0/0"
      protocol = "6"
      tcp_options {
        min = 22
        max = 22
      }
    }
  }
}

resource "oci_core_subnet" "publica" {
  compartment_id    = var.compartment_ocid
  vcn_id            = oci_core_vcn.vcn.id
  cidr_block        = "10.0.1.0/24"
  display_name      = "${local.prefixo}-subnet"
  dns_label         = "publica"
  route_table_id    = oci_core_route_table.publica.id
  security_list_ids = [oci_core_security_list.regras.id]
}
