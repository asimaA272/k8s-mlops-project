variable "cluster_name" {
  type    = string
  default = "mlops"
}
variable "nodes" {
  type    = number
  default = 2
}
variable "cpus" {
  type    = number
  default = 3
}
variable "memory" {
  type    = number
  default = 3500
}
variable "k8s_version" {
  type    = string
  default = "v1.37.0"
}
