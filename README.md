module - 05 completed 
`RetryingExtractor` uses inheritance because it is an `Extractor`, so it follows the same interface and can be used anywhere an Extractor is expected. It uses composition because it contains another Extractor and adds retry functionality without changing the original extractor's code.

Yes, we could wrap a future `ApiExtractor` inside `RetryingExtractor` without changing anything, as long as it implements the same `extract()` method.
