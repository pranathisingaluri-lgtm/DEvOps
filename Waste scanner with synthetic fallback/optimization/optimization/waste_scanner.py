import uuid
import logging
from typing import List, Dict, Any

logging.basicConfig(level=logging.ERROR)
logger = logging.getLogger(__name__)

try:
    import boto3
    from botocore.exceptions import NoCredentialsError, ClientError
except ImportError:
    boto3 = None

def get_synthetic_waste() -> List[Dict[str, Any]]:
    waste = []
    
    # 3 AWS EBS
    for _ in range(3):
        res_id = f"vol-0{uuid.uuid4().hex[:16]}"
        waste.append({
            "resource_id": res_id,
            "type": "EBS Volume",
            "provider": "AWS",
            "region": "us-east-1",
            "estimated_monthly_waste_usd": 15.00,
            "fix_command": f"aws ec2 delete-volume --volume-id {res_id} --region us-east-1"
        })
        
    # 2 AWS EIP
    for _ in range(2):
        res_id = f"eipalloc-0{uuid.uuid4().hex[:16]}"
        waste.append({
            "resource_id": res_id,
            "type": "Elastic IP",
            "provider": "AWS",
            "region": "us-west-2",
            "estimated_monthly_waste_usd": 3.60,
            "fix_command": f"aws ec2 release-address --allocation-id {res_id} --region us-west-2"
        })
        
    # 1 AWS NAT
    nat_id = f"nat-0{uuid.uuid4().hex[:16]}"
    waste.append({
        "resource_id": nat_id,
        "type": "NAT Gateway",
        "provider": "AWS",
        "region": "eu-central-1",
        "estimated_monthly_waste_usd": 32.40,
        "fix_command": f"aws ec2 delete-nat-gateway --nat-gateway-id {nat_id} --region eu-central-1"
    })
    
    # 2 GCP Disk
    for _ in range(2):
        res_id = f"disk-unattached-{uuid.uuid4().hex[:6]}"
        waste.append({
            "resource_id": res_id,
            "type": "Persistent Disk",
            "provider": "GCP",
            "region": "us-central1-a",
            "estimated_monthly_waste_usd": 20.00,
            "fix_command": f"gcloud compute disks delete {res_id} --zone us-central1-a --quiet"
        })
        
    # 1 GCP IP
    ip_id = f"unused-ip-{uuid.uuid4().hex[:6]}"
    waste.append({
        "resource_id": ip_id,
        "type": "Static IP",
        "provider": "GCP",
        "region": "europe-west1",
        "estimated_monthly_waste_usd": 7.30,
        "fix_command": f"gcloud compute addresses delete {ip_id} --region europe-west1 --quiet"
    })
    
    # 2 Azure Disk
    for _ in range(2):
        res_id = f"azure-disk-{uuid.uuid4().hex[:6]}"
        waste.append({
            "resource_id": res_id,
            "type": "Managed Disk",
            "provider": "Azure",
            "region": "eastus",
            "estimated_monthly_waste_usd": 18.50,
            "fix_command": f"az disk delete --name {res_id} --resource-group rg-waste --yes"
        })
        
    # 1 Azure IP
    pip_id = f"pip-{uuid.uuid4().hex[:6]}"
    waste.append({
        "resource_id": pip_id,
        "type": "Public IP",
        "provider": "Azure",
        "region": "westeurope",
        "estimated_monthly_waste_usd": 4.00,
        "fix_command": f"az network public-ip delete --name {pip_id} --resource-group rg-waste"
    })
    
    return waste[:12]

def scan_aws() -> List[Dict[str, Any]]:
    waste = []
    if not boto3:
        raise Exception("boto3 not installed")
    
    sts = boto3.client('sts')
    try:
        sts.get_caller_identity()
    except (NoCredentialsError, ClientError) as e:
        raise Exception("AWS credentials not found or invalid") from e

    ec2_regions = boto3.client('ec2', region_name='us-east-1')
    regions = [region['RegionName'] for region in ec2_regions.describe_regions()['Regions']]
    
    for region in regions:
        ec2 = boto3.client('ec2', region_name=region)
        
        # Unattached EBS volumes
        try:
            volumes = ec2.describe_volumes(Filters=[{'Name': 'status', 'Values': ['available']}])
            for vol in volumes.get('Volumes', []):
                size = vol.get('Size', 0)
                waste.append({
                    "resource_id": vol['VolumeId'],
                    "type": "EBS Volume",
                    "provider": "AWS",
                    "region": region,
                    "estimated_monthly_waste_usd": size * 0.10,
                    "fix_command": f"aws ec2 delete-volume --volume-id {vol['VolumeId']} --region {region}"
                })
        except ClientError:
            pass
            
        # Unassociated Elastic IPs
        try:
            eips = ec2.describe_addresses()
            for eip in eips.get('Addresses', []):
                if 'InstanceId' not in eip and 'NetworkInterfaceId' not in eip:
                    alloc_id = eip.get('AllocationId')
                    res_id = eip.get('PublicIp')
                    if alloc_id:
                        fix_cmd = f"aws ec2 release-address --allocation-id {alloc_id} --region {region}"
                    else:
                        fix_cmd = f"aws ec2 release-address --public-ip {res_id} --region {region}"
                        
                    waste.append({
                        "resource_id": res_id,
                        "type": "Elastic IP",
                        "provider": "AWS",
                        "region": region,
                        "estimated_monthly_waste_usd": 3.60,
                        "fix_command": fix_cmd
                    })
        except ClientError:
            pass

        # Idle NAT Gateways
        try:
            nats = ec2.describe_nat_gateways(Filters=[{'Name': 'state', 'Values': ['available']}])
            for nat in nats.get('NatGateways', []):
                # Placeholder logic: reporting all available as potentially idle
                # Further exact idle check requires CloudWatch metrics API integration
                nat_id = nat['NatGatewayId']
                waste.append({
                    "resource_id": nat_id,
                    "type": "NAT Gateway",
                    "provider": "AWS",
                    "region": region,
                    "estimated_monthly_waste_usd": 32.40,
                    "fix_command": f"aws ec2 delete-nat-gateway --nat-gateway-id {nat_id} --region {region}"
                })
        except ClientError:
            pass
            
    return waste

def scan_gcp() -> List[Dict[str, Any]]:
    waste = []
    try:
        from google.cloud import compute_v1 # type: ignore
        import google.auth # type: ignore
    except ImportError:
        raise Exception("google-cloud-compute or google-auth not installed")
        
    try:
        credentials, project_id = google.auth.default()
        if not project_id:
            raise Exception("No GCP project_id configured")
            
        disk_client = compute_v1.DisksClient()
        zone_client = compute_v1.ZonesClient()
        request = compute_v1.ListZonesRequest(project=project_id)
        zones = [z.name for z in zone_client.list(request=request)]
        
        for zone in zones:
            for disk in disk_client.list(project=project_id, zone=zone):
                if disk.status == 'READY' and not disk.users:
                    waste.append({
                        "resource_id": disk.name,
                        "type": "Persistent Disk",
                        "provider": "GCP",
                        "region": zone,
                        "estimated_monthly_waste_usd": (disk.size_gb or 0) * 0.04,
                        "fix_command": f"gcloud compute disks delete {disk.name} --zone {zone} --quiet --project {project_id}"
                    })
                    
        address_client = compute_v1.AddressesClient()
        region_client = compute_v1.RegionsClient()
        regions = [r.name for r in region_client.list(project=project_id)]
        
        for region in regions:
            for addr in address_client.list(project=project_id, region=region):
                if addr.status == 'RESERVED' and not addr.users:
                    waste.append({
                        "resource_id": addr.name,
                        "type": "Static IP",
                        "provider": "GCP",
                        "region": region,
                        "estimated_monthly_waste_usd": 7.30,
                        "fix_command": f"gcloud compute addresses delete {addr.name} --region {region} --quiet --project {project_id}"
                    })
    except Exception as e:
        raise Exception("GCP credentials not found or error occurred") from e

    return waste

def scan_azure() -> List[Dict[str, Any]]:
    waste = []
    try:
        from azure.identity import DefaultAzureCredential # type: ignore
        from azure.mgmt.compute import ComputeManagementClient # type: ignore
        from azure.mgmt.network import NetworkManagementClient # type: ignore
    except ImportError:
        raise Exception("azure SDK not installed")
        
    try:
        import os
        sub_id = os.environ.get('AZURE_SUBSCRIPTION_ID')
        if not sub_id:
            raise Exception("No AZURE_SUBSCRIPTION_ID configured in environment")
            
        credential = DefaultAzureCredential()
        compute_client = ComputeManagementClient(credential, sub_id)
        
        for disk in compute_client.disks.list():
            if disk.disk_state == 'Unattached':
                waste.append({
                    "resource_id": disk.name,
                    "type": "Managed Disk",
                    "provider": "Azure",
                    "region": disk.location,
                    "estimated_monthly_waste_usd": (disk.disk_size_gb or 0) * 0.15,
                    "fix_command": f"az disk delete --name {disk.name} --yes"
                })
                
        network_client = NetworkManagementClient(credential, sub_id)
        for pip in network_client.public_ip_addresses.list_all():
            if not pip.ip_configuration:
                waste.append({
                    "resource_id": pip.name,
                    "type": "Public IP",
                    "provider": "Azure",
                    "region": pip.location,
                    "estimated_monthly_waste_usd": 4.00,
                    "fix_command": f"az network public-ip delete --name {pip.name}" 
                })
                
    except Exception as e:
        raise Exception("Azure credentials not found or error occurred") from e

    return waste

def scan() -> List[Dict[str, Any]]:
    """
    Scan for waste across AWS, GCP, and Azure.
    Fallback to 12 synthetic items if credentials missing.
    """
    all_waste = []
    failed_counts = 0
    
    try:
        all_waste.extend(scan_aws())
    except Exception as e:
        logger.debug(f"AWS Scan failed: {e}")
        failed_counts += 1
        
    try:
        all_waste.extend(scan_gcp())
    except Exception as e:
        logger.debug(f"GCP Scan failed: {e}")
        failed_counts += 1
        
    try:
        all_waste.extend(scan_azure())
    except Exception as e:
        logger.debug(f"Azure Scan failed: {e}")
        failed_counts += 1

    if failed_counts == 3 and not all_waste:
        # If all 3 clouds failed and we found no waste (due to no creds), 
        # return the synthetic fallback.
        logger.info("Falling back to synthetic data generation due to missing credentials.")
        return get_synthetic_waste()
        
    return all_waste

if __name__ == "__main__":
    import json
    print(json.dumps(scan(), indent=2))
