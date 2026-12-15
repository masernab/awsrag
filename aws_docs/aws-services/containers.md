

# ![AWS Containers category icon](https://docs.aws.amazon.com/whitepapers/latest/aws-overview/images/containers-icon.jpg)Containers

AWS offers services that give you a secure place to store and manage your container images, orchestration that manages when and where your containers run, and flexible compute engines to power your containers. AWS can help manage your containers and their deployments for you, so you don't have to worry about the underlying infrastructure.

Each service is described after the diagram. To help you decide which service best meets your needs, see [Choosing an AWS container service](https://docs.aws.amazon.com/decision-guides/latest/containers-on-aws-how-to-choose/choosing-aws-container-service.html) or [Amazon Lightsail, AWS Elastic Beanstalk, or Amazon EC2?](https://docs.aws.amazon.com/decision-guides/latest/lightsail-elastic-beanstalk-ec2/lightsail-elastic-beanstalk-ec2.html). For general information, see [Containers on AWS](https://aws.amazon.com/containers/services/).

![Diagram showing AWS container services](https://docs.aws.amazon.com/whitepapers/latest/aws-overview/images/container-options-on-aws.png)


**Topics**
+ [Amazon Elastic Container Registry](#amazon-elastic-container-registry)
+ [Amazon Elastic Container Service](#amazon-elastic-container-service)
+ [Amazon Elastic Kubernetes Service](#amazon-eks)
+ [AWS App2Container](#aws-app2container)
+ [Red Hat OpenShift Service on AWS](#red-hat-openshift-service-on-aws)

Return to [AWS services](amazon-web-services-cloud-platform.md).

## Amazon Elastic Container Registry
<a name="amazon-elastic-container-registry"></a>

[Amazon Elastic Container Registry](https://aws.amazon.com/ecr/) (Amazon ECR) is a fully managed Docker container registry that makes it easy for developers to store, manage, and deploy Docker container images. Amazon ECR is integrated with [Amazon Elastic Container Service](https://aws.amazon.com/ecs/) (Amazon ECS), simplifying your development to production workﬂow. Amazon ECR eliminates the need to operate your own container repositories or worry about scaling the underlying infrastructure. Amazon ECR hosts your images in a highly available and scalable architecture, allowing you to reliably deploy containers for your applications. Integration with [AWS Identity and Access Management](security-services.md#aws-identity-and-access-management) (IAM) provides resource-level control of each repository. With Amazon ECR, there are no upfront fees or commitments. You pay only for the amount of data you store in your repositories and data transferred to the internet. 

## Amazon Elastic Container Service
<a name="amazon-elastic-container-service"></a>

[Amazon Elastic Container Service](https://aws.amazon.com/ecs/) (Amazon ECS) is a highly scalable, high-performance container orchestration service that supports Docker containers and allows you to easily run and scale containerized applications on AWS. Amazon ECS eliminates the need for you to install and operate your own container orchestration software, manage and scale a cluster of virtual machines (VMs), or schedule containers on those VMs. 

With simple API calls, you can launch and stop Docker-enabled applications, query the complete state of your application, and access many familiar features such as IAM roles, security groups, load balancers, Amazon CloudWatch Events, CloudFormation templates, and AWS CloudTrail logs.

## Amazon Elastic Kubernetes Service
<a name="amazon-eks"></a>

[Amazon Elastic Kubernetes Service](https://aws.amazon.com/eks/) (Amazon EKS) makes it easy to deploy, manage, and scale containerized applications using Kubernetes on AWS. 

Amazon EKS runs the Kubernetes management infrastructure for you across multiple AWS Availability Zones to eliminate a single point of failure. Amazon EKS is certified Kubernetes conformant so you can use existing tooling and plugins from partners and the Kubernetes community. Applications running on any standard Kubernetes environment are fully compatible and can be easily migrated to Amazon EKS.

## AWS App2Container
<a name="aws-app2container"></a>

[AWS App2Container](https://aws.amazon.com/app2container/) (A2C) is a command-line tool for modernizing .NET and Java applications into containerized applications. A2C analyzes and builds an inventory of all applications running in VMs, on-premises or in the cloud. You simply select the application you want to containerize, and A2C packages the application artifact and identified dependencies into container images, configures the network ports, and generates the ECS task and Kubernetes pod definitions. A2C provisions, through CloudFormation, the cloud infrastructure and CI/CD pipelines required to deploy the containerized .NET or Java application into production. With A2C, you can easily modernize your existing applications and standardize the deployment and operations through containers.

## Red Hat OpenShift Service on AWS
<a name="red-hat-openshift-service-on-aws"></a>

[Red Hat OpenShift Service on AWS](https://aws.amazon.com/rosa/) (ROSA) provides an integrated experience to use OpenShift. If you are already familiar with OpenShift, you can accelerate your application development process by leveraging familiar OpenShift APIs and tools for deployments on AWS. With ROSA, you can use the wide range of AWS compute, database, analytics, machine learning (ML), networking, mobile, and other services to build secure and scalable applications faster. ROSA comes with pay-as-you-go hourly and annual billing, a 99.95% SLA, and joint support from AWS and Red Hat.

ROSA makes it easier for you to focus on deploying applications and accelerating innovation by moving the cluster lifecycle management to Red Hat and AWS. With ROSA, you can run containerized applications with your existing OpenShift workflows and reduce the complexity of management.

Return to [AWS services](amazon-web-services-cloud-platform.md).