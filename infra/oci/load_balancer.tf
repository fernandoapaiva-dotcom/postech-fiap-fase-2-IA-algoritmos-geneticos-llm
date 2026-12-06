# =============================================================================
# Load Balancer (substitui o nginx do docker-compose local)
# -----------------------------------------------------------------------------
# Shape "flexible" com 10 Mbps = elegível ao Always Free (1 por tenancy).
# Ele distribui as requisições (ROUND_ROBIN) entre as VMs do pool e tira de
# circulação qualquer VM cujo /saude não responda.
# =============================================================================
resource "oci_load_balancer_load_balancer" "lb" {
  compartment_id = var.compartment_ocid
  display_name   = "${local.prefixo}-lb"
  shape          = "flexible"
  subnet_ids     = [oci_core_subnet.publica.id]
  is_private     = false

  shape_details {
    minimum_bandwidth_in_mbps = 10
    maximum_bandwidth_in_mbps = 10
  }
}

resource "oci_load_balancer_backend_set" "api" {
  load_balancer_id = oci_load_balancer_load_balancer.lb.id
  name             = "api-triagem"
  policy           = "ROUND_ROBIN"

  # Mesmo papel do HEALTHCHECK do Dockerfile: só recebe tráfego quem está saudável
  health_checker {
    protocol            = "HTTP"
    port                = 8000
    url_path            = "/saude"
    return_code         = 200
    interval_ms         = 10000
    timeout_in_millis   = 3000
    retries             = 3
  }
}

resource "oci_load_balancer_listener" "http" {
  load_balancer_id         = oci_load_balancer_load_balancer.lb.id
  name                     = "http"
  default_backend_set_name = oci_load_balancer_backend_set.api.name
  port                     = 80
  protocol                 = "HTTP"

  # O /explicar espera a LLM (2-3 s); damos folga para não cortar a conexão
  connection_configuration {
    idle_timeout_in_seconds = 120
  }
}
