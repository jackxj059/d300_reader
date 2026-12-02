import { request } from "/utils/api";


export const featureApi = (operation, method = "get", data, headers) => {
  return request("/api/d300_reader/", operation, method, data, headers);
};
