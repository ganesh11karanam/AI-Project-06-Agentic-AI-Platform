"""Read-only REST adapter contract and bounded retry tests."""
import httpx
import pytest
from app.tools import EnterpriseRESTClient


def test_rest_client_get_and_bearer_propagation():
    observed=[]
    def handler(request):
        observed.append((request.method,request.headers.get("Authorization")))
        return httpx.Response(200,json={"status":"healthy"})
    client=EnterpriseRESTClient("http://finance.test",retries=0,client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert client.get("/health",token="opaque-read-token")=={"status":"healthy"}
    assert observed==[("GET","Bearer opaque-read-token")]


def test_rest_client_does_not_retry_http_status_errors():
    calls=[]
    def handler(request):
        calls.append(request.method)
        return httpx.Response(401,json={"error":"unauthorized"})
    client=EnterpriseRESTClient("http://finance.test",retries=3,client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(httpx.HTTPStatusError): client.get("/api/v1/customers")
    assert calls==["GET"]


def test_rest_client_retries_only_read_transport_failure_then_succeeds():
    calls=[]
    def handler(request):
        calls.append(request.method)
        if len(calls)==1: raise httpx.ConnectError("temporary test failure",request=request)
        return httpx.Response(200,json={"items":[]})
    client=EnterpriseRESTClient("http://finance.test",retries=1,client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert client.get("/api/v1/customers")=={"items":[]}
    assert calls==["GET","GET"]


def test_rest_client_reports_backend_unavailable_after_bounded_retries():
    def handler(request): raise httpx.ConnectError("backend unavailable",request=request)
    client=EnterpriseRESTClient("http://finance.test",retries=1,client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(httpx.ConnectError): client.get("/api/v1/customers")
