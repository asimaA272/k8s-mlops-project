resource "null_resource" "minikube" {
  triggers = {
    name   = var.cluster_name
    nodes  = var.nodes
    cpus   = var.cpus
    memory = var.memory
  }

  provisioner "local-exec" {
    command = "minikube start -p ${var.cluster_name} --driver=docker --nodes=${var.nodes} --cpus=${var.cpus} --memory=${var.memory} --kubernetes-version=${var.k8s_version}"
  }

  provisioner "local-exec" {
    command = "minikube -p ${var.cluster_name} addons enable ingress"
  }

  provisioner "local-exec" {
    when    = destroy
    command = "minikube delete -p ${self.triggers.name}"
  }
}

resource "kubernetes_namespace" "mlflow" {
  metadata { name = "mlflow" }
  depends_on = [null_resource.minikube]
}

resource "kubernetes_namespace" "serving" {
  metadata { name = "serving" }
  depends_on = [null_resource.minikube]
}

output "cluster_name" {
  value = var.cluster_name
}
