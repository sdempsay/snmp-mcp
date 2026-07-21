# snmp-mcp

## Goals

1. Create an mcp service that either:
  a. Wraps around the snmpwalk family of cli tools
  b. Uses a small open-source snmp reading tool
2. Works as a stdio MCP server
3. Is configured to get SNMP community keys from a file by CIDR `network: 192.168.1.0/24, community: readonly`
4. Can do basic walks and queries

## Design

The goals don't specify a what language is used, this would be a balance of if there is a library available that works already,
if something (like a bash script) can easily wrap that functionality, and what has good support for stdio mcp services. While
I generally lean towards java, because I know it, I am not against doing it in bash, rust, or python with good justification.

## Usage
I want to be able to ask human questions like "how long has 192.168.1.1 been up", or "what os is 192.168.1.5 have". Even better
would be the ability to read a mapping (like an ansible inventory.yaml file" and say "report the uptime for all of the zookeeper
servers"

